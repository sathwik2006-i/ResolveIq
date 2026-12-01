# Database Incident Runbook

## Application reports database connection timeout
1. Check the database service health in the approved monitoring dashboard.
2. Confirm whether the issue affects one application instance or multiple applications.
3. Check recent deployment and configuration changes.
4. Review database connection-pool usage and active connection counts.
5. Check network connectivity between the application service and database endpoint.
6. If the database service is unavailable, connection capacity is exhausted, or data integrity may be affected, escalate to the Database Operations team.

Do not restart a production database, delete records, change firewall rules, or modify credentials without approval from the authorized on-call engineer.

## Database authentication error
1. Verify that the application is using the currently approved secret reference.
2. Check the secret-management service status.
3. Confirm whether a credential rotation or deployment happened recently.
4. Never copy database passwords or access tokens into tickets or chat messages.
5. Escalate to Database Operations if the approved secret reference is valid but authentication still fails.
