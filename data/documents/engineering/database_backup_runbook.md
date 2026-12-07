Version: 2.1
Date: 2025-01-18

# Database Backup and Restore Runbook

## Backup Schedule
Production databases are backed up nightly at 02:00 UTC and retained for 35 days.

## Restore Procedure
To restore, request approval from the on-call lead then run the restore job against a new instance.

## Recovery Targets
The recovery point objective is 15 minutes and the recovery time objective is 2 hours.
