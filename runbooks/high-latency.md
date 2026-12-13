# High API latency

Alert: `ApiLatencyP99High`, p99 above 800 ms for 5 minutes.

1. Check whether one endpoint or all of them are slow on the latency dashboard.
2. All slow: look at database CPU and connection count first.
3. One slow: check the last deploy of that service and roll back if it started after the deploy.
4. Post an update in the incident channel every 15 minutes.
