# ADR-001: Break-Glass Procedure for Production Access

**Status:** Accepted  
**Date:** 2026-09-24  
**Owner:** @Kishan-Thanki

---

## Context

All production deployments are pull-based (Watchtower monitors GHCR). No inbound SSH access is required for normal operations. However, rare emergencies may require direct host access.

## Decision

Break-glass access is allowed **only** under these conditions:

### Triggering Criteria
- Automated deployment is failing and blocking a critical fix
- Container health checks are failing and auto-restart is not recovering
- Data corruption or security incident requiring immediate mitigation

### Process

1. **Declare the emergency** — Post in the team channel with: reason, approver, expected duration.
2. **Use audited session access only** — Access via cloud provider session manager (e.g. AWS SSM, GCP IAP). No direct SSH with a private key.
3. **Time-limit the session** — Maximum 1 hour per session.
4. **Log everything** — All commands run in the session are recorded.
5. **Reproduce as PR within 24 hours** — Any change made during break-glass must be committed as a PR and merged through normal CI. The host is then reconciled or replaced.
6. **Write a break-glass note** — A short post-incident note is added to this file or a linked incident doc.

### What is NOT allowed during break-glass
- Running `git pull` and restarting containers manually as a substitute for a proper deploy
- Leaving the host in a state that differs from what's in `main`
- Using personal SSH keys or long-lived credentials

---

## Consequences

- Break-glass bypasses zero-touch automation intentionally and temporarily.
- Every use must be reviewed and documented.
- Repeated break-glass for the same reason indicates a gap in the deploy pipeline that must be fixed.

---

## Break-Glass Log

| Date | Reason | Approver | Duration | PR |
|------|--------|----------|----------|----|
| _none yet_ | | | | |
