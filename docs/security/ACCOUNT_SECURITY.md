# Accounts and sign-in (audit package 2)

Date: 2026-12-23. Branch `feature/preventvital-account-security`, stacked on package 1 (`b3b25e6`). Findings: AUD-06-002, 003, 004,
005, 006 and 009 of the [system audit](../audit/MASTER_SYSTEM_AUDIT.md).

> Developer self-verification with synthetic accounts on one computer. **Not a penetration test, not an independent review and not
> a certification.** Nothing is merged or deployed. Clinical gates, the four unmet emergency targets of package 1, the 28 weaknesses
> and the 81 hazards are unchanged.

## 1. Status of the findings

| Finding | Before | Now | Status |
|---|---|---|---|
| 06-003 Sign-in limit | Lost at every worker restart, separate in every process | One count in the database for all processes; a crash or restart keeps it | Remediated, review pending |
| 06-002 Password recovery | The link led to a 404 page; no page offered a reset | Whole journey works in a browser; links end after 30 minutes and work once | Remediated, review pending. **Needs a mail service from the owner** |
| 06-004 Staff second factor | Password only | No staff rights without a code from an authenticator app | Remediated, review pending. Not phishing-resistant (section 3) |
| 06-005 Missing environment setting | Started in development mode | Does not start; unsafe production settings are refused by name, never by value | Remediated, review pending |
| 06-006 Account enumeration | Registration answered 409 for a known address; reset took 200 ms against 3 ms | Same answer and the same work for every address; the rest goes by mail | Remediated, review pending. Small remaining signal (section 6) |
| 06-009 Cookies | Chat cookie Secure on Render only | Secure, HttpOnly and SameSite=Lax on both cookies in production | Remediated, review pending |

## 2. How it works now

**Limits** (`preventvital/core/ratelimit.py`, table `rate_limits`). A sliding-window counter per account, address or network. The
row is locked while it is counted, so simultaneous requests cannot pass together. Keys are stored as keyed hashes, never as an
address or IP. Expired rows are removed. No Redis was added: PostgreSQL is already required. If the database fails, sign-in closes.
Two limits stay in process memory on purpose: the anonymous chat and the public knowledge question. Both must recognise an
emergency while the database is down.

**Registration.** The form takes an e-mail address and always gives the same answer. The mail holds a signed link that is valid for
24 hours; the password is chosen there. No account exists before that, so an address is always confirmed. A known address gets a
mail that says so.

**Password recovery.** The link carries its token after the `#`, so it reaches no server log or referrer. Tokens are random, stored as a hash and
marked as used by one atomic statement. A new password ends every session, closes other links and is reported to the owner by mail.
It never signs anybody in and never touches the second factor.

**Staff second factor** (`preventvital/accounts/second_factor.py`). Every request looks up the session in one place
(`core/authz.py`). For a person with a staff role and no completed second factor that lookup answers "nobody", so the new API,
the older pages and direct calls are all covered.

| Step | Protection |
|---|---|
| Setting up | Password, plus a setup code that an administrator or the operator hands over in person (72 hours, one use, never mailed), plus a first code |
| Code | RFC 6238, 6 digits, 30 seconds, one step of clock difference, each code once. 5 wrong codes in 15 minutes block; 50 in a row need an administrator |
| Recovery codes | 10, one use each, 120 random bits, stored as hashes, shown once. Use is reported by mail |
| Lost app and codes | Another administrator or the command line restarts the setup. That ends all sessions. Nobody can restart their own |
| Changing roles or factors | A code from the last 15 minutes is needed again |
| Stored key | Encrypted with the health-data keys and included in key rotation and erasure |

**Sessions.** Ended after 30 minutes without use and after 12 hours. The token changes at every sign-in and at the second step. Signing in again
ends the earlier session of that browser. People can sign out their other devices in the settings. Changing requests need a CSRF
token and a matching origin, as before. In production the cookie is named `__Host-session`, which browsers accept only over HTTPS from this host.

**Start-up checks.** Production stops with a list of setting names if the session key, data keys, database, mail service, public
address or another required value is missing or unsafe. Mail goes only to a server with a valid certificate.

## 3. Choice of the second factor

| | Authenticator app (TOTP) | Passkey (WebAuthn) |
|---|---|---|
| Stops a stolen or guessed password | Yes | Yes |
| Stops a false sign-in page | **No** | Yes |
| New dependency | None (RFC 6238 is about 10 lines) | A maintained server library is advisable |
| Depends on the final web address | No | Yes: a passkey belongs to one domain |
| Works on every staff computer | Yes | Needs a device or security key |

TOTP was built because hosting and domain are not decided, and passkeys made for a temporary address would stop working. NIST SP 800-63B-4
says that typed codes are not phishing-resistant and that a phishing-resistant option must be offered at its level AAL2. **This is not
met.** Passkeys are the recommended next step once the domain is fixed.
Sources: [NIST SP 800-63B-4](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-63B-4.pdf),
[RP ID rules](https://web.dev/articles/webauthn-rp-id), [OWASP passkey guide](https://cheatsheetseries.owasp.org/cheatsheets/Passkey_Security_Cheat_Sheet.html).
All were read as search summaries, because this environment cannot open the NIST site. The NIST figures of 100 failures and 15
characters come from secondary pages and need a check against the original.

## 4. Before and after

Same script on both versions: `docs/audit/scripts/account_security.py`; results in `docs/audit/results/account_security_{before,after}.json`.

| Measurement | Before | After |
|---|---|---|
| Wrong passwords possible after a restart, once blocked | 10 | 0 |
| Wrong passwords with two processes (limit 10) | 20 | 10 |
| Attack of the audit: 1,300 cheap requests that force a restart | sign-in open again after 1,050 | stays blocked |
| Page behind the reset link | 404 | 200 |
| One reset link used 8 times at the same moment | 8 worked | 1 worked, 7 refused |
| Administrator's list of accounts with the password only | 200 | 401 |
| Registration, known and unknown address | 409 and 201 | same 202 |
| Registration time, known / unknown (median) | 3.0 / 89.7 ms | 5.8 / 5.0 ms |
| Reset request time, known / unknown, slow mail server (150 ms) | 200.0 / 2.9 ms | 6.1 / 5.9 ms |
| Sign-in time, known / unknown | 48.2 / 46.2 ms | 60.9 / 58.7 ms |
| Start without an environment setting | runs in development mode | refused |
| Start with weak production settings | runs | refused |
| Chat cookie in production | not Secure | Secure |
| Mail to a server with an unknown certificate | sent | refused |

Times are medians from one computer. They show the size of a difference, not a guarantee.

## 5. Verification matrix

Tests: A `tests/security/test_account_security.py`, B `tests/security/test_production_settings.py`, P
`tests/security/test_account_security_postgres.py` (real PostgreSQL), J `tools/browser/account_journey.js` (browser, 21 of 21 checks).

| Requirement | Verified by |
|---|---|
| Patient and staff sign-in | J; A `test_every_session_with_staff_rights_has_a_second_factor`; `tools/browser/patient_journey.js` (65 of 65) |
| Second-factor bypass | A: every route that needs an account or a role is called with the password only; older pages; role given during a session; reset of the password; replayed and simultaneous codes; guessing across restarts |
| Reset replay | A and P: one link used many times at once; older links; links after a password change |
| Expired and invalid tokens | A: changed, expired and mixed-up registration and reset links |
| Limits after restarts and crashes | A and P: three processes that end without any clean-up, then a new one; the restart attack of the audit (`docs/audit/scripts/recycle.py`) |
| Simultaneous requests | A and P: 12 requests at once against a limit of 10 (P: 5); 45 attempts in three processes against a limit of 20 |
| Exhaustion | A: many different keys, mail floods, slow and failing mail server, database down |
| Enumeration | A: same body, status and number of password checks and mails; script of section 4 for time |
| Session end | A: reset, password change, sign-out elsewhere, sign-out half way, second-factor restart |
| Direct API access | A and `tests/security/test_access_sweep.py`: every route, by role |
| Production settings and secrets | B: each setting removed in turn; no value in output, log or error answer |
| Clinical release gates | B `test_the_production_journey_and_the_closed_gates`; unchanged package 1 tests |
| Accessibility | axe-core: 0 violations on the new pages, light and dark, two widths; visible focus on every stop |

## 6. What remains

| Residual risk | Size and reason |
|---|---|
| A false page can collect password and code | Passkeys need the final domain |
| Two staff members can help each other past the setup | Handing over the setup code in person is a procedure, not code. **[SPEC]** identity check |
| Up to 1.5 times the limit within one window | Property of the sliding counter; the long-run rate holds |
| Somebody can block another person's sign-in for up to 15 minutes, and after 100 failures until a password reset | Accepted: the alternative is free guessing. A reset link opens the account again |
| Background work for a known address may slow the next request a little | Not measurable in the test; limited to 3 to 5 requests an hour per address |
| A mail in the queue is lost if the process crashes | The person asks again. The failure of a mail server is recorded |
| Patients have no second factor; minimum password length 12 | Outside this package. NIST asks for 15 characters when the password is the only factor. Owner decision |
| The first request over plain HTTP before HSTS is known | Redirected; the cookies are not sent |
| An operator with the database and the keys can do anything | Unchanged; separate duties |

**External blockers:** a mail service with credentials; hosting and the final HTTPS address; an independent penetration test; a
written identity check for handing over setup codes; legal review of the account mails and of the retention of security records **[LEGAL]**.

## 7. After an upgrade

Staff accounts cannot sign in until they have a setup code. Run this once per person and hand the code over in person:

```bash
flask --app app preventvital reset-second-factor --email clinician@example.org
```

Migration `0021` ends no patient session, but the new cookie name asks everybody to sign in again.
