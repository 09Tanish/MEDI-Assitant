"""Does the worker recycling (max_requests) clear the sign-in limiter and running anonymous chats?  python recycle.py URL"""
import http.cookiejar, json, sys, urllib.request, urllib.error
U = sys.argv[1]; J = http.cookiejar.CookieJar(); o = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(J))
def call(m, p, b=None, h=None):
    r = urllib.request.Request(U + p, method=m, data=None if b is None else json.dumps(b).encode(), headers={"Content-Type": "application/json", **(h or {})})
    try:
        with o.open(r) as x: return x.status, json.loads(x.read())
    except urllib.error.HTTPError as e: return e.code, {}
cid = call("POST", "/api/chat", {"message": "I have fever and headache"})[1]["conversation"]["id"]
t = {"X-CSRF-Token": call("GET", "/api/v1/auth/csrf")[1]["csrf_token"]}
def tries():
    n = 0
    while n < 40 and call("POST", "/api/v1/auth/login", {"email": "a@example.test", "password": "wrong-Passw0rd-" + str(n)}, t)[0] == 401: n += 1
    return n
first = tries(); again = tries(); sent = 0; reopened = 0
while sent < 1300 and not reopened:
    for _ in range(50): call("GET", "/api/health")
    sent += 50
    if call("POST", "/api/v1/auth/login", {"email": "a@example.test", "password": "wrong-Passw0rd-x"}, t)[0] == 401: reopened = sent
print(json.dumps({"attempts_before_block": first, "attempts_while_blocked": again, "cheap_requests_until_sign_in_reopened": reopened,
                  "more_attempts_then": tries(), "chat_still_there": call("GET", f"/api/conversations/{cid}")[0]}))
