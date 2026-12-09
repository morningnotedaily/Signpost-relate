"""The demo knowledge graph for Signpost.

A single fictional product ("Lumen", a subscription billing platform) is used so the
graph is coherent: services depend on each other, decisions supersede each other,
incidents point at the decision they produced, and people own both.

Everything here is invented for the demo build.  No real person or company data.
"""

from __future__ import annotations

SERVICES = [
    dict(
        id="checkout-api",
        name="checkout-api",
        team="Payments",
        stack="TypeScript / Fastify",
        criticality="tier-1",
        status="active",
        summary="Public checkout API: carts, payment intents and charge creation. "
        "Every request carries a cart fingerprint and is expected to be retry-safe.",
    ),
    dict(
        id="payments-worker",
        name="payments-worker",
        team="Payments",
        stack="Go",
        criticality="tier-1",
        status="active",
        summary="Consumes charge.requested and refund.requested from event-bus, calls the "
        "PSP, writes the ledger and emits charge.settled. Owns the charge state machine.",
    ),
    dict(
        id="ledger-db",
        name="ledger-db",
        team="Payments",
        stack="PostgreSQL 16",
        criticality="tier-1",
        status="active",
        summary="Append-only ledger of money movements in integer minor units. "
        "The source of truth for balances, refunds and reconciliation.",
    ),
    dict(
        id="invoice-renderer",
        name="invoice-renderer",
        team="Billing",
        stack="Python / WeasyPrint",
        criticality="tier-2",
        status="active",
        summary="Turns priced line items into invoice PDFs and credit notes. "
        "Runs in a worker pool that is busiest in the last three days of a month.",
    ),
    dict(
        id="pricing-engine",
        name="pricing-engine",
        team="Billing",
        stack="Python",
        criticality="tier-2",
        status="active",
        summary="Resolves price lists, discounts and proration into line items. "
        "Serves a read-heavy cache in front of the price tables.",
    ),
    dict(
        id="tax-service",
        name="tax-service",
        team="Billing",
        stack="Go",
        criticality="tier-2",
        status="active",
        summary="Tax determination and jurisdiction lookup. Calls Avalara synchronously "
        "and stores the returned breakdown on the invoice.",
    ),
    dict(
        id="webhook-dispatcher",
        name="webhook-dispatcher",
        team="Platform",
        stack="Go",
        criticality="tier-2",
        status="active",
        summary="Delivers merchant webhooks with retries, signing and a per-merchant "
        "ordering guarantee.",
    ),
    dict(
        id="auth-gateway",
        name="auth-gateway",
        team="Platform",
        stack="Go / Ory Hydra",
        criticality="tier-1",
        status="active",
        summary="Issues and verifies internal JWTs, publishes JWKS and holds the "
        "signing keys used by every service.",
    ),
    dict(
        id="notification-service",
        name="notification-service",
        team="Growth",
        stack="Node.js",
        criticality="tier-3",
        status="active",
        summary="Sends customer email and in-app notices for payment, invoice and "
        "dunning events.",
    ),
    dict(
        id="refunds-service",
        name="refunds-service",
        team="Payments",
        stack="Go",
        criticality="tier-3",
        status="deprecated",
        summary="Legacy refund service with its own database. Read-only since the "
        "merge into payments-worker; kept for historical refund lookup only.",
    ),
    dict(
        id="admin-portal",
        name="admin-portal",
        team="Growth",
        stack="TypeScript / React",
        criticality="tier-3",
        status="active",
        summary="Internal support tool: look up charges, trigger refunds, replay "
        "webhooks and impersonate merchant sessions.",
    ),
    dict(
        id="event-bus",
        name="event-bus",
        team="Platform",
        stack="Kafka 3.7",
        criticality="tier-1",
        status="active",
        summary="Topic-per-domain event backbone. At-least-once delivery, 7-day "
        "retention, consumer groups per service.",
    ),
]

DECISIONS = [
    dict(
        id="ADR-004",
        title="Give refunds their own service",
        status="superseded",
        date="2025-11-12",
        summary="Refunds ran as a separate Go service with its own database so the "
        "charge and refund lifecycles could change independently. Superseded when the "
        "two lifecycles kept needing the same state machine.",
    ),
    dict(
        id="ADR-007",
        title="Store money as integer minor units",
        status="accepted",
        date="2025-12-02",
        summary="All amounts are integer minor units with an explicit ISO currency. "
        "Floating point is rejected at the API boundary and at the ledger writer.",
    ),
    dict(
        id="ADR-012",
        title="Charge synchronously inside checkout-api",
        status="superseded",
        date="2026-01-18",
        summary="checkout-api called the PSP inline so a client got a final charge "
        "result in one request. Superseded because a slow PSP turned into a slow "
        "checkout and a retry storm.",
    ),
    dict(
        id="ADR-014",
        title="Client-generated idempotency keys",
        status="superseded",
        date="2026-02-24",
        summary="Clients generate an Idempotency-Key header and must retry with the "
        "same key; checkout-api trusted the header. Superseded because one web client "
        "regenerated the key on every retry and charged customers twice.",
    ),
    dict(
        id="ADR-016",
        title="The ledger is the source of truth",
        status="accepted",
        date="2026-02-28",
        summary="Postgres ledger rows are authoritative for balances. Events are "
        "advisory and may be replayed; a balance can always be rebuilt from the ledger.",
    ),
    dict(
        id="ADR-019",
        title="Merge refunds into payments-worker",
        status="accepted",
        date="2026-03-05",
        summary="refunds-service is deprecated. Refund work moves into payments-worker "
        "so charges and refunds share one state machine and one ledger writer.",
    ),
    dict(
        id="ADR-021",
        title="Charge asynchronously through event-bus",
        status="accepted",
        date="2026-03-11",
        summary="checkout-api emits charge.requested and returns 202; payments-worker "
        "performs the PSP call and emits charge.settled. Clients poll or receive a "
        "webhook for the final result.",
    ),
    dict(
        id="ADR-023",
        title="At-least-once events with consumer-side dedupe",
        status="accepted",
        date="2026-03-19",
        summary="Every consumer dedupes on event_id. Producers never promise "
        "exactly-once delivery; ordering is guaranteed per merchant only.",
    ),
    dict(
        id="ADR-026",
        title="Invoices render only in invoice-renderer",
        status="accepted",
        date="2026-04-02",
        summary="pricing-engine returns priced line items and nothing else. PDF and "
        "credit-note rendering lives in invoice-renderer so the pricing path stays fast.",
    ),
    dict(
        id="ADR-028",
        title="Delegate tax to tax-service",
        status="accepted",
        date="2026-04-14",
        summary="Tax determination is delegated to tax-service, which wraps Avalara. "
        "The returned breakdown is stored per invoice line for audit.",
    ),
    dict(
        id="ADR-029",
        title="Internal JWTs with a 15-minute TTL",
        status="accepted",
        date="2026-04-21",
        summary="auth-gateway issues ES256 tokens valid for 15 minutes; services verify "
        "locally against a cached JWKS so the gateway is not on every request path.",
    ),
    dict(
        id="ADR-030",
        title="Cache prices for 10 minutes per price list",
        status="superseded",
        date="2026-05-06",
        summary="pricing-engine cached each price list in memory for 10 minutes. "
        "Superseded after a price-list edit served stale prices for six hours during a "
        "cache warm-up race.",
    ),
    dict(
        id="ADR-031",
        title="Derive idempotency keys server-side",
        status="accepted",
        date="2026-06-02",
        summary="checkout-api derives the key from merchant, cart fingerprint and a "
        "24-hour window, and ignores any client-supplied header. The same cart retried "
        "inside the window resolves to the same charge.",
    ),
    dict(
        id="ADR-033",
        title="Webhook retries: exponential backoff, 24-hour window",
        status="accepted",
        date="2026-06-15",
        summary="Failed webhook deliveries retry with exponential backoff for 24 hours, "
        "then park in a dead-letter topic that support can replay from admin-portal.",
    ),
    dict(
        id="ADR-038",
        title="notification-service consumes events directly",
        status="accepted",
        date="2026-07-01",
        summary="notification-service reads payment and invoice topics itself instead of "
        "being called by each producer, so send failures cannot fail a payment.",
    ),
    dict(
        id="ADR-040",
        title="Dual-write the ledger during migration",
        status="deprecated",
        date="2026-07-20",
        summary="While the ledger was split, payments-worker wrote to both the old and "
        "the new tables. Deprecated after the tables diverged; removed in favour of a "
        "single write plus replay.",
    ),
    dict(
        id="ADR-042",
        title="Cache prices per price-list version with no expiry",
        status="superseded",
        date="2026-08-04",
        summary="Keyed the cache by price-list version and never expired the entry. "
        "Superseded because a rollback re-used an older version key and served the "
        "rolled-back prices.",
    ),
    dict(
        id="ADR-045",
        title="Single-write ledger with replay backfill",
        status="accepted",
        date="2026-08-19",
        summary="The ledger has exactly one writer (payments-worker). Historical rows "
        "are backfilled by replaying event-bus into a shadow table and swapping it in.",
    ),
    dict(
        id="ADR-048",
        title="Price cache keyed by version with event invalidation",
        status="accepted",
        date="2026-10-06",
        summary="The price cache key includes a monotonically increasing version and is "
        "invalidated by a price-list.updated event, so a rollback publishes a new "
        "version instead of re-using an old key.",
    ),
    dict(
        id="ADR-052",
        title="Rotate signing keys with an overlapping JWKS",
        status="accepted",
        date="2026-11-03",
        summary="New signing keys are published in JWKS 24 hours before first use and "
        "the old key stays verifiable for 30 days, so rotation does not log anyone out.",
    ),
    dict(
        id="ADR-053",
        title="Proration is computed by pricing-engine at plan change",
        status="accepted",
        date="2026-11-18",
        summary="On an upgrade or downgrade, pricing-engine prorates the unused part of "
        "the current cycle and the remainder of the new one, and returns two line items. "
        "invoice-renderer groups them under a single 'plan change' heading.",
    ),
]

INCIDENTS = [
    dict(
        id="INC-108",
        title="Duplicate charges after a client retry storm",
        severity="sev1",
        date="2026-02-20",
        summary="A web client regenerated its idempotency key on every retry during a "
        "PSP slowdown; 412 customers were charged twice. Refunds were issued manually "
        "over three days.",
    ),
    dict(
        id="INC-117",
        title="Duplicate charges again, this time with an empty key",
        severity="sev1",
        date="2026-05-28",
        summary="A mobile SDK sent retries without the Idempotency-Key header. "
        "checkout-api accepted them and created parallel charges. The postmortem "
        "concluded the key cannot be trusted to the client at all.",
    ),
    dict(
        id="INC-121",
        title="Ledger divergence during the dual-write migration",
        severity="sev1",
        date="2026-06-08",
        summary="Old and new ledger tables disagreed on 1,904 rows after a worker "
        "restart replayed a partial batch. Balances were rebuilt from events and the "
        "dual-write removed.",
    ),
    dict(
        id="INC-125",
        title="Webhook backlog stalled an event-bus partition",
        severity="sev2",
        date="2026-06-22",
        summary="One merchant's slow endpoint blocked a partition for 40 minutes; "
        "deliveries for 6,000 other merchants queued behind it until the dispatcher "
        "isolated the partition.",
    ),
    dict(
        id="INC-131",
        title="Month-end invoices timed out",
        severity="sev2",
        date="2026-07-14",
        summary="PDF rendering for 22,000 invoices queued behind tax lookups on the "
        "last day of the month; 1,300 invoices were delivered 9 hours late.",
    ),
    dict(
        id="INC-134",
        title="Stale price served for six hours",
        severity="sev2",
        date="2026-08-01",
        summary="A price-list edit landed during cache warm-up and the old prices "
        "stayed in memory for six hours, overcharging 87 subscriptions for one cycle.",
    ),
    dict(
        id="INC-139",
        title="Refund paid twice for a merged merchant",
        severity="sev1",
        date="2026-08-27",
        summary="A merchant merge left two refund records for the same charge; "
        "payments-worker and the legacy refunds-service each paid one out.",
    ),
    dict(
        id="INC-143",
        title="Revoked token accepted until TTL expiry",
        severity="sev2",
        date="2026-09-30",
        summary="A compromised support session kept working for 15 minutes after "
        "revocation because services verified the token locally and cached the JWKS.",
    ),
    dict(
        id="INC-146",
        title="Duplicate notification emails on replay",
        severity="sev3",
        date="2026-10-21",
        summary="A topic replay after a consumer reset sent 8,300 duplicate receipt "
        "emails; notification-service did not dedupe on event_id.",
    ),
]

DOCS = [
    dict(
        id="DOC-payments-runbook",
        title="Payments runbook",
        path="docs/runbooks/payments.md",
        updated="2026-11-20",
        summary="How to read a charge failure, where the idempotency key comes from, "
        "how to replay a stuck charge and how to reconcile the ledger before escalating.",
    ),
    dict(
        id="DOC-ledger-invariants",
        title="Ledger invariants and schema",
        path="docs/ledger/invariants.md",
        updated="2026-09-02",
        summary="Every balance must equal the sum of ledger rows for its account. The "
        "ledger is append-only; corrections are new rows, never edits.",
    ),
    dict(
        id="DOC-month-end",
        title="Month-end invoice checklist",
        path="docs/billing/month-end.md",
        updated="2026-11-28",
        summary="Order of operations for closing a month: freeze price lists, run tax "
        "pre-pass, render invoices in batches, then release dunning.",
    ),
    dict(
        id="DOC-webhooks",
        title="Webhook delivery contract",
        path="docs/platform/webhooks.md",
        updated="2026-10-15",
        summary="Signature header, retry schedule, ordering guarantee and how to replay "
        "from the dead-letter topic without duplicating side effects.",
    ),
    dict(
        id="DOC-tax",
        title="Tax engine integration notes",
        path="docs/billing/tax.md",
        updated="2026-06-30",
        summary="Which Avalara endpoint is used per jurisdiction, how the breakdown is "
        "stored, and what to do when tax-service returns a partial result.",
    ),
    dict(
        id="DOC-onboarding",
        title="Onboarding: follow the money",
        path="docs/onboarding/money-path.md",
        updated="2026-10-02",
        summary="A walkthrough of the money path for new engineers: a click on checkout "
        "becomes an event, a PSP call, a ledger row and a webhook, in that order.",
    ),
    dict(
        id="DOC-refunds-migration",
        title="Refunds migration notes",
        path="docs/payments/refunds-migration.md",
        updated="2026-03-06",
        summary="Migration plan for refunds: refunds-service keeps ownership of refund "
        "state until the payments-worker state machine covers partial refunds.",
    ),
    dict(
        id="DOC-pricing-cache",
        title="Pricing cache design",
        path="docs/billing/pricing-cache.md",
        updated="2026-05-06",
        summary="The price cache holds each price list for ten minutes to keep checkout "
        "latency low; cache misses fall back to the price tables.",
    ),
    dict(
        id="DOC-auth-tokens",
        title="Auth token lifecycle",
        path="docs/platform/auth.md",
        updated="2026-11-05",
        summary="How tokens are issued, verified, revoked and rotated, and why services "
        "cache the JWKS instead of calling auth-gateway on every request.",
    ),
    dict(
        id="DOC-event-catalog",
        title="Event catalog",
        path="docs/platform/events.md",
        updated="2026-09-12",
        summary="Every event type with its producer, consumers, payload and dedupe key. "
        "event_id is the only supported dedupe key.",
    ),
    dict(
        id="DOC-incident-review",
        title="Postmortem: duplicate charges (INC-117)",
        path="docs/postmortems/2026-05-28-duplicate-charges.md",
        updated="2026-06-01",
        summary="Timeline of the second duplicate-charge incident, why the client-key "
        "approach failed twice, and the server-side key that replaced it.",
    ),
    dict(
        id="DOC-idempotency",
        title="Idempotency keys, end to end",
        path="docs/payments/idempotency.md",
        updated="2026-11-22",
        summary="Where the key is derived, which fields go into the cart fingerprint, "
        "how long the dedupe window lasts, and what a retry returns while the first "
        "charge is still in flight.",
    ),
]

PEOPLE = [
    dict(id="P-aria", name="Aria Chen", role="Payments lead", team="Payments", tz="Asia/Singapore"),
    dict(id="P-diego", name="Diego Ramos", role="Payments engineer", team="Payments", tz="Europe/Lisbon"),
    dict(id="P-priya", name="Priya Nair", role="Billing lead", team="Billing", tz="Asia/Kolkata"),
    dict(id="P-tom", name="Tom Becker", role="Platform lead", team="Platform", tz="Europe/Berlin"),
    dict(id="P-yuki", name="Yuki Sato", role="Platform engineer", team="Platform", tz="Asia/Tokyo"),
    dict(id="P-nadia", name="Nadia Haddad", role="Billing engineer", team="Billing", tz="Europe/Paris"),
    dict(id="P-sam", name="Sam Okafor", role="Growth engineer", team="Growth", tz="Africa/Lagos"),
    dict(id="P-lena", name="Lena Fischer", role="Payments engineer", team="Payments", tz="Europe/Berlin"),
]

TASKS = [
    dict(
        id="T-101",
        title="Fix duplicate charges on checkout retries",
        summary="Customers are charged twice when the checkout page retries after a "
        "timeout. Find what already exists and tell me what to change.",
        target=["checkout-api", "payments-worker"],
    ),
    dict(
        id="T-102",
        title="Add proration when a subscription upgrades mid-cycle",
        summary="An upgrade today should charge the difference for the rest of the "
        "cycle and show it as its own invoice line.",
        target=["pricing-engine", "invoice-renderer"],
    ),
    dict(
        id="T-103",
        title="Cut month-end invoice generation time",
        summary="Invoices for the last day of the month take nine hours. Find the "
        "bottleneck and the constraints we already agreed on.",
        target=["invoice-renderer"],
    ),
    dict(
        id="T-104",
        title="Stop refund webhooks from being lost",
        summary="Merchants miss refund.settled events when their endpoint is down. "
        "Make delivery survive a multi-hour outage.",
        target=["webhook-dispatcher", "payments-worker"],
    ),
    dict(
        id="T-105",
        title="Rotate auth signing keys without logging users out",
        summary="The signing key is two years old. Rotate it without invalidating live "
        "sessions or breaking services that cache the JWKS.",
        target=["auth-gateway"],
    ),
    dict(
        id="T-106",
        title="Backfill ledger entries missing after the incident",
        summary="After the ledger incident some accounts are short a few movements. "
        "Backfill them without double-counting.",
        target=["ledger-db", "payments-worker"],
    ),
]

# Relationships: (type, from_id, to_id)
EDGES = [
    # --- services depend on services -------------------------------------
    ("DEPENDS_ON", "checkout-api", "auth-gateway"),
    ("DEPENDS_ON", "checkout-api", "payments-worker"),
    ("DEPENDS_ON", "checkout-api", "pricing-engine"),
    ("DEPENDS_ON", "checkout-api", "event-bus"),
    ("DEPENDS_ON", "payments-worker", "ledger-db"),
    ("DEPENDS_ON", "payments-worker", "event-bus"),
    ("DEPENDS_ON", "payments-worker", "tax-service"),
    ("DEPENDS_ON", "invoice-renderer", "ledger-db"),
    ("DEPENDS_ON", "invoice-renderer", "pricing-engine"),
    ("DEPENDS_ON", "invoice-renderer", "tax-service"),
    ("DEPENDS_ON", "webhook-dispatcher", "event-bus"),
    ("DEPENDS_ON", "webhook-dispatcher", "auth-gateway"),
    ("DEPENDS_ON", "notification-service", "event-bus"),
    ("DEPENDS_ON", "admin-portal", "checkout-api"),
    ("DEPENDS_ON", "admin-portal", "invoice-renderer"),
    ("DEPENDS_ON", "admin-portal", "auth-gateway"),
    ("DEPENDS_ON", "refunds-service", "ledger-db"),
    # --- decisions about services ----------------------------------------
    ("ABOUT", "ADR-004", "refunds-service"),
    ("ABOUT", "ADR-007", "ledger-db"),
    ("ABOUT", "ADR-007", "pricing-engine"),
    ("ABOUT", "ADR-012", "checkout-api"),
    ("ABOUT", "ADR-014", "checkout-api"),
    ("ABOUT", "ADR-014", "payments-worker"),
    ("ABOUT", "ADR-016", "ledger-db"),
    ("ABOUT", "ADR-019", "payments-worker"),
    ("ABOUT", "ADR-019", "refunds-service"),
    ("ABOUT", "ADR-021", "checkout-api"),
    ("ABOUT", "ADR-021", "payments-worker"),
    ("ABOUT", "ADR-021", "event-bus"),
    ("ABOUT", "ADR-023", "event-bus"),
    ("ABOUT", "ADR-023", "webhook-dispatcher"),
    ("ABOUT", "ADR-026", "invoice-renderer"),
    ("ABOUT", "ADR-026", "pricing-engine"),
    ("ABOUT", "ADR-028", "tax-service"),
    ("ABOUT", "ADR-029", "auth-gateway"),
    ("ABOUT", "ADR-030", "pricing-engine"),
    ("ABOUT", "ADR-031", "checkout-api"),
    ("ABOUT", "ADR-031", "payments-worker"),
    ("ABOUT", "ADR-033", "webhook-dispatcher"),
    ("ABOUT", "ADR-038", "notification-service"),
    ("ABOUT", "ADR-038", "event-bus"),
    ("ABOUT", "ADR-040", "ledger-db"),
    ("ABOUT", "ADR-040", "payments-worker"),
    ("ABOUT", "ADR-042", "pricing-engine"),
    ("ABOUT", "ADR-045", "ledger-db"),
    ("ABOUT", "ADR-045", "payments-worker"),
    ("ABOUT", "ADR-048", "pricing-engine"),
    ("ABOUT", "ADR-052", "auth-gateway"),
    ("ABOUT", "ADR-053", "pricing-engine"),
    ("ABOUT", "ADR-053", "invoice-renderer"),
    # --- supersession chains ---------------------------------------------
    ("SUPERSEDES", "ADR-019", "ADR-004"),
    ("SUPERSEDES", "ADR-031", "ADR-014"),
    ("SUPERSEDES", "ADR-021", "ADR-012"),
    ("SUPERSEDES", "ADR-045", "ADR-040"),
    ("SUPERSEDES", "ADR-042", "ADR-030"),
    ("SUPERSEDES", "ADR-048", "ADR-042"),
    # --- incidents --------------------------------------------------------
    ("AFFECTED", "INC-108", "checkout-api"),
    ("AFFECTED", "INC-108", "payments-worker"),
    ("AFFECTED", "INC-117", "checkout-api"),
    ("AFFECTED", "INC-117", "payments-worker"),
    ("AFFECTED", "INC-121", "ledger-db"),
    ("AFFECTED", "INC-125", "webhook-dispatcher"),
    ("AFFECTED", "INC-125", "event-bus"),
    ("AFFECTED", "INC-131", "invoice-renderer"),
    ("AFFECTED", "INC-134", "pricing-engine"),
    ("AFFECTED", "INC-139", "payments-worker"),
    ("AFFECTED", "INC-139", "refunds-service"),
    ("AFFECTED", "INC-143", "auth-gateway"),
    ("AFFECTED", "INC-146", "notification-service"),
    # --- the decision an incident produced --------------------------------
    ("LED_TO", "INC-108", "ADR-014"),
    ("LED_TO", "INC-117", "ADR-031"),
    ("LED_TO", "INC-121", "ADR-045"),
    ("LED_TO", "INC-134", "ADR-042"),
    ("LED_TO", "INC-139", "ADR-019"),
    ("LED_TO", "INC-143", "ADR-052"),
    # --- documentation ----------------------------------------------------
    ("DOCUMENTS", "DOC-payments-runbook", "payments-worker"),
    ("DOCUMENTS", "DOC-payments-runbook", "checkout-api"),
    ("DOCUMENTS", "DOC-ledger-invariants", "ledger-db"),
    ("DOCUMENTS", "DOC-month-end", "invoice-renderer"),
    ("DOCUMENTS", "DOC-month-end", "pricing-engine"),
    ("DOCUMENTS", "DOC-webhooks", "webhook-dispatcher"),
    ("DOCUMENTS", "DOC-tax", "tax-service"),
    ("DOCUMENTS", "DOC-onboarding", "checkout-api"),
    ("DOCUMENTS", "DOC-onboarding", "payments-worker"),
    ("DOCUMENTS", "DOC-onboarding", "ledger-db"),
    ("DOCUMENTS", "DOC-refunds-migration", "payments-worker"),
    ("DOCUMENTS", "DOC-refunds-migration", "refunds-service"),
    ("DOCUMENTS", "DOC-pricing-cache", "pricing-engine"),
    ("DOCUMENTS", "DOC-auth-tokens", "auth-gateway"),
    ("DOCUMENTS", "DOC-event-catalog", "event-bus"),
    ("DOCUMENTS", "DOC-incident-review", "checkout-api"),
    ("DOCUMENTS", "DOC-idempotency", "checkout-api"),
    ("DOCUMENTS", "DOC-idempotency", "payments-worker"),
    # --- docs reference decisions ----------------------------------------
    ("MENTIONS", "DOC-refunds-migration", "ADR-004"),
    ("MENTIONS", "DOC-pricing-cache", "ADR-030"),
    ("MENTIONS", "DOC-payments-runbook", "ADR-031"),
    ("MENTIONS", "DOC-payments-runbook", "ADR-021"),
    ("MENTIONS", "DOC-incident-review", "ADR-031"),
    ("MENTIONS", "DOC-incident-review", "ADR-014"),
    ("MENTIONS", "DOC-auth-tokens", "ADR-029"),
    ("MENTIONS", "DOC-auth-tokens", "ADR-052"),
    ("MENTIONS", "DOC-event-catalog", "ADR-023"),
    ("MENTIONS", "DOC-ledger-invariants", "ADR-016"),
    ("MENTIONS", "DOC-ledger-invariants", "ADR-045"),
    ("MENTIONS", "DOC-month-end", "ADR-026"),
    ("MENTIONS", "DOC-tax", "ADR-028"),
    ("MENTIONS", "DOC-webhooks", "ADR-033"),
    ("MENTIONS", "DOC-idempotency", "ADR-031"),
    ("MENTIONS", "DOC-idempotency", "ADR-021"),
    # --- ownership --------------------------------------------------------
    ("OWNS", "P-aria", "checkout-api"),
    ("OWNS", "P-aria", "payments-worker"),
    ("OWNS", "P-diego", "payments-worker"),
    ("OWNS", "P-diego", "ledger-db"),
    ("OWNS", "P-priya", "pricing-engine"),
    ("OWNS", "P-priya", "invoice-renderer"),
    ("OWNS", "P-tom", "event-bus"),
    ("OWNS", "P-tom", "webhook-dispatcher"),
    ("OWNS", "P-yuki", "auth-gateway"),
    ("OWNS", "P-nadia", "tax-service"),
    ("OWNS", "P-nadia", "invoice-renderer"),
    ("OWNS", "P-sam", "notification-service"),
    ("OWNS", "P-sam", "admin-portal"),
    ("OWNS", "P-lena", "refunds-service"),
    ("OWNS", "P-lena", "checkout-api"),
    # --- authorship -------------------------------------------------------
    ("AUTHORED", "P-aria", "ADR-012"),
    ("AUTHORED", "P-aria", "ADR-014"),
    ("AUTHORED", "P-aria", "ADR-021"),
    ("AUTHORED", "P-aria", "ADR-031"),
    ("AUTHORED", "P-diego", "ADR-016"),
    ("AUTHORED", "P-diego", "ADR-040"),
    ("AUTHORED", "P-diego", "ADR-045"),
    ("AUTHORED", "P-priya", "ADR-026"),
    ("AUTHORED", "P-priya", "ADR-030"),
    ("AUTHORED", "P-priya", "ADR-042"),
    ("AUTHORED", "P-priya", "ADR-048"),
    ("AUTHORED", "P-priya", "ADR-053"),
    ("AUTHORED", "P-tom", "ADR-023"),
    ("AUTHORED", "P-tom", "ADR-033"),
    ("AUTHORED", "P-yuki", "ADR-029"),
    ("AUTHORED", "P-yuki", "ADR-052"),
    ("AUTHORED", "P-nadia", "ADR-028"),
    ("AUTHORED", "P-sam", "ADR-038"),
    ("AUTHORED", "P-diego", "DOC-ledger-invariants"),
    ("AUTHORED", "P-aria", "DOC-payments-runbook"),
    ("AUTHORED", "P-aria", "DOC-idempotency"),
    ("AUTHORED", "P-tom", "DOC-webhooks"),
    # --- tasks ------------------------------------------------------------
    ("TARGETS", "T-101", "checkout-api"),
    ("TARGETS", "T-101", "payments-worker"),
    ("TARGETS", "T-102", "pricing-engine"),
    ("TARGETS", "T-102", "invoice-renderer"),
    ("TARGETS", "T-103", "invoice-renderer"),
    ("TARGETS", "T-104", "webhook-dispatcher"),
    ("TARGETS", "T-104", "payments-worker"),
    ("TARGETS", "T-105", "auth-gateway"),
    ("TARGETS", "T-106", "ledger-db"),
    ("TARGETS", "T-106", "payments-worker"),
]
