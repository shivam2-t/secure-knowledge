Version: 3.4
Date: 2025-03-08

# Deployment Process

## Release Schedule
Production releases happen on Tuesdays and Thursdays at 14:00 UTC. There are no releases on Fridays.

## Approvals
Every production deployment requires one code review approval and passing CI checks.

## Rollback
If error rate exceeds 2 percent after a deploy, roll back using the deploy tool's rollback command.
