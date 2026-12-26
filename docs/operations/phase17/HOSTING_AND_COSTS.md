# Hosting and cost comparison (DR-01, DR-08)

> **Prepared by the developer. Nothing was deployed, bought or connected. No approval, no certification, no permission to deploy.**

**How prices were read.** On 2026-12-26 through a search service that quotes the providers' pages; the pages themselves could not be opened from the
development machine. **C** = the search quoted the provider's current price page. **O** = seen in an older page of the provider or a third-party site.
**E** = the developer's estimate. US dollars per month, without tax. Ask for a quotation before deciding.

## 1. Hosts

| | Render (described in `render.yaml`) | DigitalOcean | Amazon Lightsail | Oracle Cloud, always free | Own computer |
|---|---|---|---|---|---|
| Region in India | **No.** Oregon, Ohio, Virginia, Frankfurt, Singapore ([regions](https://render.com/docs/regions)) | Yes, Bangalore: servers, PostgreSQL, volumes, object storage ([availability](https://docs.digitalocean.com/platform/regional-availability/)) | Yes, Mumbai, with half the free traffic ([prices](https://aws.amazon.com/lightsail/pricing/)) | Not confirmed | – |
| Server, 2 GB | 25 C ([prices](https://render.com/pricing)) | not confirmed | not confirmed | – | 0 |
| Server, 4 GB | 85 C | 24 O ([prices](https://www.digitalocean.com/pricing/droplets)) | 24 C ([sizes](https://docs.aws.amazon.com/lightsail/latest/userguide/amazon-lightsail-bundles.html)); Mumbai price not shown | 0 | 0 |
| Managed PostgreSQL, smallest | 6 (256 MB), 19 (1 GB), storage 0.30 per GB, C | from 15 C ([prices](https://www.digitalocean.com/pricing/managed-databases)) | 15 (1 GB), 30 (2 GB), with standby 30 and 60, C | none | – |
| Disk | 0.25 per GB C | not confirmed | 0.10 per GB C | included | – |
| Snapshots, backups | Daily snapshot of the disk (documentation, read earlier) | 20% (weekly) or 30% (daily) of the server price C | 0.05 per GB C | – | – |
| Object storage | none of its own | 5 for 250 GB C ([prices](https://docs.digitalocean.com/products/spaces/details/pricing/)) | 1 for 5 GB, 3 for 100 GB, 5 for 250 GB C | – | – |
| Work for the operator | Least | Server care when not using managed parts | The same | The most | – |
| Actual limits | No India region; the disk ties the service to one instance | Firewall, updates and HTTPS on the server are your work | The same; few database sizes | See below | Only for the demonstration |

Google Cloud (Mumbai) and Fly.io were looked at; no price for Mumbai could be confirmed, so they are not compared.

### Free offers are for trying, not for running

| Offer | Limits | Fit |
|---|---|---|
| Render free ([rules](https://render.com/docs/free)) | Sleeps after 15 minutes without visitors; no disk; database of 1 GB **deleted after 30 days, without backup** | **Unusable:** reports would be lost, emergency answers would wait for the start; memory too small |
| Oracle always free ([rules](https://docs.oracle.com/en-us/iaas/Content/FreeTier/resourceref.htm)) | Reported cut to 2 processors and 12 GB in 2026 ([report](https://www.infoq.com/news/2026/07/oracle-cloud-free-tier-limits/)); idle servers may be taken back; ARM processors, for which the image was never built or tested | Trials with invented data at most |
| UptimeRobot free ([prices](https://uptimerobot.com/pricing)) | 50 checks, every 5 minutes; whether commercial use is allowed was contradictory | Second eye for staging |

## 2. Monthly costs

| | 1. Local demonstration | 2. Private staging | 3. Small controlled pilot | 4. Production |
|---|---:|---:|---:|---:|
| Compute | 0 | 24–25 | 24–48 | 48–170 E |
| Database | 0 | 0 on the server, or 6–15 | 60 (2 GB with standby) | 120–250 E |
| Storage | 0 | 3 | 5 | 10–40 E |
| Backups, second place, list of deletions apart | 0 | 5 | 10–15 E | 20–60 E |
| Monitoring and logs (180 days) | 0 | 0 | 10–40 E | 50–200 E |
| Mail | 0 | 0–1 | 1 | 5–20 E |
| Protection in front of the service | 0 | 0 | 0–25 E | 25–200 E |
| **Total for services** | **0** | **about 30–50** | **about 110–200** | **about 280–950** |
| Maintenance, hours of a person, E | 1 | 4–8 | 20–40 | half a post or more, and people on duty |

Mail: Amazon SES asks 0.10–0.16 per 1,000 messages ([prices](https://aws.amazon.com/ses/pricing/)). No language model is used, so a question costs nothing.
Staging on Render as described in `render.yaml`: 25 + 2.50 + 6 + 0.30 per GB = **about 35**. This agrees with the estimate of 2026-12-23 in the runbook.

**What costs more than servers, once or each year** (not in the table):

| Item | Amount | Source |
|---|---|---|
| Penetration test of a web application in India | about INR 1.2–3.5 lakh; from an auditor listed by CERT-In 2–5 lakh or more | Offers on [vendors' pages](https://cybersecify.com/blog/penetration-testing-cost-india-2026/), so rather advertising than evidence |
| Clinical safety officer, two reviewers for each text | no figure | Ask |
| Lawyers: medical device, data protection, licences; PyMuPDF licence | no figure | Ask |
| Ethics committee, insurance of a study | no figure | Ask |
| People on duty | the largest running cost | Owner |

## 3. Recommendation

1. **Now: the local demonstration, 0 dollars.** Nothing in Phase 17 needs a server.
2. **Staging only when a tester or operator is there to use it**, for some weeks, with invented data, in a region in India so that the trial resembles the later
   service: one 4 GB server and a managed database at DigitalOcean (Bangalore) or Lightsail (Mumbai), about 40 dollars. Render is simpler, but cannot become
   the host of a pilot if logs have to stay in India.
3. **No server for a pilot before the opinions exist** (medical device, data protection, ethics). They can change what is built and where.

**The owner decides. No account was opened and nothing was bought.**
