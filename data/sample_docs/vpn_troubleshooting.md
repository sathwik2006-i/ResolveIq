# VPN Troubleshooting Runbook

## Authentication failed
If an employee sees an authentication failed message while connecting to the corporate VPN:
1. Ask the employee to confirm that they are using their current corporate username.
2. Ask them to verify their password by signing in to the approved company identity portal.
3. Check whether the account is locked in the identity-management console. Only an authorized identity administrator may unlock an account.
4. Confirm that multi-factor authentication (MFA) is enabled and that the employee can approve the sign-in request.
5. If the credentials and MFA are valid, check the VPN gateway service status in the approved monitoring dashboard.
6. If the VPN gateway is unavailable or multiple users are affected, escalate the incident to the Network Operations team.

Do not ask an employee to share their password, MFA code, recovery code, or session token in a support ticket.

## VPN connects but internal sites do not load
1. Confirm whether the employee can reach the internal DNS resolver.
2. Ask the employee to disconnect and reconnect using the approved VPN client.
3. Check the DNS and routing configuration against the current company workstation baseline.
4. If several employees are affected, escalate to Network Operations with timestamps and affected locations.
