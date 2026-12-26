# 6. What is left out on one computer

Accepted, 27 December 2026

**Why it came up:** bookSum runs on one Mac inside a private network.

**Decision:** No Nginx, TLS, email, Prometheus, Loki, Tempo or Grafana in this repository. The app already offers metrics on port 9464, JSON logs with request ids, and traces when `OTLP_ENDPOINT` is set.

**What follows:** Before it faces the internet it needs a proxy with HTTPS, secure cookies and alerts on failed jobs.
