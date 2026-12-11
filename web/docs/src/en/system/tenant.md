# Multi-tenant

django-tenants: one schema per tenant. Platform creates tenant + domain; tenant uses its hostname for admin/POS/CRM.

## Troubleshooting

Wrong site → DNS/Nginx/Domain row. Cross-tenant cookie mix → clear cookies. Missing menus → re-provision seeds / plan features.
