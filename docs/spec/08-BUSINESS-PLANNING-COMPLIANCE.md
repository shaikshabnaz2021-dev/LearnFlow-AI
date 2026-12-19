# 08 — LearnFlow AI — Business Planning & Compliance Specification

- **Status:** Wave 0.8 — Draft
- **Version:** 0.1
- **Dependencies:** PRD v0.4, ADR-007, ADR-008, ADR-009, ADR-013, 05-MCP-INTEGRATION-SPEC, 06-RATE-LIMITING.md, 07-UI-UX-DESIGN.md
- **Open Decisions Resolved:** X6 (Payment Provider), X8 (AWS Region), X9 (AWS Cost)

## 1. Business Model Validation

### 1.1 Pricing Hypothesis Test Plan (Resolves D-010)

**Hypothesis:** ₹149/month Pro tier is viable for India-first B2C market

#### 1.1.1 Validation Metrics

| Metric | Target | Measurement Method | Timeline |
|--------|--------|-------------------|----------|
| **Willingness to Pay (WTP)** | ≥ 15% of surveyed users at ₹149 | Survey (Van Westendorp/Price Sensitivity Meter) | Pre-launch (Week 1-2) |
| **Free→Pro Conversion** | 3–5% within 90 days | Cohort analysis post-launch | Post-launch (Month 3) |
| **Churn Rate (Pro)** | < 5% monthly | Subscription analytics | Post-launch (Month 1+) |
| **LTV:CAC Ratio** | > 3:1 | Unit economics model | Pre-launch (Week 3) |
| **Payback Period** | < 6 months | CAC vs. monthly margin | Pre-launch (Week 3) |

#### 1.1.2 Validation Activities

| Activity | Owner | Timeline | Deliverable |
|----------|-------|----------|-------------|
| Competitive pricing audit | PM | Week 1 | Price benchmark report (Indian EdTech) |
| Van Westendorp survey (n=200) | PM + UX | Week 1-2 | WTP curve, optimal price band |
| Landing page smoke test | PM + Growth | Week 2-3 | CTR, sign-up rate at ₹149 vs ₹199 vs ₹99 |
| Unit economics model | PM + Finance | Week 3 | LTV, CAC, payback, sensitivity analysis |
| Pricing committee review | PM + Leadership | Week 4 | Final price decision (₹149/₹199/₹99 or tiered) |

#### 1.1.3 Indian Market Context

| Factor | Insight | Implication |
|--------|---------|-------------|
| **Median EdTech spend** | ₹200–500/mo for serious learners | ₹149 is accessible but not "cheap" |
| **Price sensitivity** | High for students, lower for professionals | Student discount program needed |
| **Payment preference** | UPI > Cards > Wallets | Razorpay/UPI native integration critical |
| **Annual vs Monthly** | Annual discounts expected (15–20%) | Launch with monthly; annual in Phase 2 |
| **Free tier expectation** | Generous free tier is table stakes | Memory loop free (validated) |

#### 1.1.4 Pricing Decision Framework

```
Decision Matrix:
├── If WTP ≥ ₹199 for top 20% → Launch at ₹199 with student discount (₹99)
├── If WTP ₹149–₹199 → Launch at ₹149 (hypothesis validated)
├── If WTP < ₹149 → Launch at ₹99, revisit at 500 Pro users
└── If high variance → Tiered: ₹99 (Core), ₹199 (Pro), ₹399 (Pro+)
```

**Fallback**: If validation incomplete by Phase 1 S5, launch at ₹149 with "founding member" lock-in guarantee.

### 1.2 Revenue Projections (MVP Year 1)

| Quarter | Free Users | Pro Users | Conversion | MRR (₹) | ARR (₹) |
|---------|------------|-----------|------------|---------|---------|
| Q1 (Launch) | 500 | 15 | 3% | 2,235 | 26,820 |
| Q2 | 2,000 | 80 | 4% | 11,920 | 143,040 |
| Q3 | 5,000 | 250 | 5% | 37,250 | 447,000 |
| Q4 | 10,000 | 600 | 6% | 89,400 | 1,072,800 |

**Assumptions**: 20% MoM user growth, conversion improves with product maturity, churn 5%/month.

### 1.3 Cost Structure (Monthly at Scale)

| Cost Category | Month 3 | Month 6 | Month 12 | Notes |
|---------------|---------|---------|----------|-------|
| **AWS Infrastructure** | ₹8,000 | ₹25,000 | ₹60,000 | Fargate, RDS, S3, CloudWatch |
| **LLM API (OpenAI)** | ₹15,000 | ₹75,000 | ₹200,000 | ~₹2/active user/day (Free), ₹8 (Pro) |
| **Payment Gateway** | ₹2,000 | ₹8,000 | ₹20,000 | 2% + ₹3 per transaction (Razorpay) |
| **Domain/SSL/Tools** | ₹1,000 | ₹2,000 | ₹5,000 | |
| **Total Monthly** | ₹26,000 | ₹110,000 | ₹285,000 | |
| **% of Revenue** | 116% | 61% | 27% | Crosses breakeven ~Month 8 |

---

## 2. Payment Provider Decision (Resolves X6)

### 2.1 Decision: **Razorpay Primary, Stripe Secondary**

**Rationale:**
- **India-first**: Razorpay supports UPI, NetBanking, Wallets, EMI natively
- **Compliance**: RBI-compliant, handles GST invoicing automatically
- **Cost**: 2% + ₹3 (domestic) vs Stripe 2% + ₹3 (intl cards only)
- **Settlement**: T+2 for UPI, T+3 for cards (faster than Stripe India)
- **Developer Experience**: Excellent APIs, webhooks, dashboard
- **International**: Stripe retained for future non-INR markets (Phase 3+)

### 2.2 Integration Architecture (per 05-MCP-INTEGRATION-SPEC §3.3)

```yaml
PaymentPort Interface (Provider-Neutral):
  - create_checkout_session(user_id, plan, success_url, cancel_url) → {session_id, url}
  - create_portal_session(user_id, return_url) → {url}
  - verify_webhook(payload, signature) → {event_type, subscription_id, status}
  - get_subscription_status(provider_subscription_id) → {plan, status, period_end}

RazorpayAdapter Implementation:
  - Checkout: Razorpay Checkout (client-side) → server verification
  - Subscriptions: Razorpay Subscriptions API (automatic recurring)
  - Webhooks: payment.captured, subscription.charged, subscription.cancelled
  - GST: Automatic invoice generation with GSTIN

StripeAdapter (Future):
  - For USD/EUR markets; same PaymentPort interface
```

### 2.3 Webhook Security (per D-036)

| Requirement | Implementation |
|-------------|----------------|
| **Signature Verification** | Razorpay: `X-Razorpay-Signature` HMAC-SHA256 with webhook secret |
| **Replay Protection** | Timestamp in payload ± 5 min; `processed_events` table deduplication |
| **Idempotency** | `razorpay_payment_id` / `razorpay_subscription_id` as PK in `processed_events` |
| **Retry Policy** | Exponential backoff (1m, 5m, 15m, 1h, 6h); DLQ after 5 attempts |
| **Monitoring** | Alert on webhook failure rate > 1%; DLQ depth > 10 |

### 2.4 Subscription Lifecycle

```
States: TRIALING → ACTIVE → PAST_DUE → CANCELLED / EXPIRED
         ↓           ↓          ↓
       (upgrade)  (renewal)  (grace period 7 days)
```

| Event | Action | User Communication |
|-------|--------|-------------------|
| `subscription.charged` | Extend `current_period_end`; reset usage meters | Email: "Payment successful" |
| `payment.failed` | Set `PAST_DUE`; email retry link | Email: "Payment failed — retry" |
| `subscription.cancelled` | Set `cancel_at_period_end=true` | Email: "Cancelled — access until {date}" |
| `subscription.expired` | Downgrade to Free; enforce limits | Email: "Plan expired — downgraded" |

---

## 3. Data Protection & Privacy Compliance

### 3.1 Regulatory Scope

| Regulation | Jurisdiction | Applicability | Status |
|------------|--------------|---------------|--------|
| **DPDP Act 2023** | India | Primary (India-first market) | **Mandatory** |
| **GDPR** | EU | Secondary (if EU users) | **Best practice** |
| **CCPA/CPRA** | California, US | Tertiary (if US users) | **Best practice** |
| **IT Act 2000** | India | Electronic records, cybersecurity | **Mandatory** |

### 3.2 DPDP Act 2023 Compliance Matrix

| Requirement | Implementation | Evidence |
|-------------|----------------|----------|
| **§4: Lawful Processing** | Consent for each purpose (onboarding, analytics, marketing) | Consent records in `consent_records` table |
| **§5: Purpose Limitation** | Data used only for declared purposes; no secondary use | `data_egress_classification` in ModelGateway/skills |
| **§6: Data Minimization** | Collect only required fields; optional fields clearly marked | Onboarding: only email required initially |
| **§7: Accuracy** | User can edit profile, notes, cards; deletion on request | PATCH /users/me, DELETE /users/me |
| **§8: Storage Limitation** | Auto-delete on account deletion; 30-day grace | `deletion_certificates`, FR-PL-5 |
| **§9: Security Safeguards** | RLS, encryption at rest/transit, KMS, audit logs | ADR-003, ADR-013, ADR-010 |
| **§10: Breach Notification** | 72-hour notification to DPB + affected users | Incident response runbook (Wave 0.9) |
| **§11: Children's Data** | Age gate ≥13; parental consent for <18 | Onboarding age verification |
| **§12: Significant Data Fiduciary** | Not applicable (below threshold) | Annual assessment |
| **§13: Data Principal Rights** | Access, correction, erasure, portability, grievance | FR-PL-5, API endpoints |
| **§15: Cross-border Transfer** | Standard contractual clauses if needed | AWS Mumbai region (data stays in India) |

### 3.3 Consent Management (per ADR-013, 05-MCP-INTEGRATION-SPEC)

| Consent Type | Scope | Granularity | Withdrawal |
|--------------|-------|-------------|------------|
| **Core Processing** | Account, learning loop, billing | Bundled (required) | Account deletion only |
| **Analytics** | Usage tracking, product improvement | Separate toggle | Settings → Privacy |
| **Marketing** | Email updates, tips, offers | Separate toggle | Settings → Preferences / Unsubscribe link |
| **Integrations** | Per-provider (Drive, Calendar, Notion) | Per-provider, per-scope | Settings → Integrations → Disconnect |
| **AI Processing** | Content sent to LLM for notes/cards/exercises | Bundled in Core | Opt-out = no AI features |

**Consent Record Schema** (from `consent_records` table):
```json
{
  "user_id": "uuid",
  "provider": "core|analytics|marketing|google_drive|openai",
  "scopes": "learning_loop,billing,analytics",
  "surface": "in-app|email|webhook",
  "granted_at": "timestamp",
  "withdrawn_at": "timestamp|null",
  "metadata": {"ui_version": "1.0", "ip_hash": "sha256", "ua_hash": "sha256"}
}
```

### 3.4 Data Subject Rights API

| Right | Endpoint | SLA | Implementation |
|-------|----------|-----|----------------|
| **Access** | GET /users/me/export | 24 hours | Async job → JSON/CSV download |
| **Rectification** | PATCH /users/me | Immediate | Standard update |
| **Erasure** | DELETE /users/me | 30 days | Async job → `deletion_certificates` |
| **Portability** | GET /users/me/export | 24 hours | Same as Access |
| **Restriction** | POST /users/me/restrict-processing | 48 hours | Flag → suppress processing |
| **Objection** | POST /users/me/object-processing | 48 hours | Flag → suppress specific processing |
| **Grievance** | POST /grievance | 72 hours acknowledgment | Ticket → support workflow |

### 3.5 Data Processing Agreement (DPA)

- **With OpenAI**: Standard DPA executed; no training on customer data
- **With Razorpay**: Standard DPA; PCI-DSS Level 1 certified
- **With AWS**: DPA included in AWS Customer Agreement
- **Sub-processors**: Listed in privacy policy; 30-day notice for changes

### 3.6 Privacy by Design (Technical Measures)

| Measure | Implementation |
|---------|----------------|
| **Data Minimization** | Optional fields not required; progressive profiling |
| **Pseudonymization** | `user_id` = Cognito `sub` (opaque); no PII in analytics events |
| **Encryption** | At rest: AES-256 (RDS, S3); In transit: TLS 1.3; Tokens: KMS envelope |
| **Access Control** | RLS + transaction-scoped context; least-privilege IAM roles |
| **Audit Logging** | All data access via `audit_logs`; immutable, tamper-evident |
| **Retention** | Auto-delete per policy; manual override only by DPO |
| **Incident Response** | Runbook: detect → contain → assess → notify (72h) → remediate |

---

## 4. AWS Region & Infrastructure Sizing (Resolves X8, X9)

### 4.1 Region Decision: **ap-south-1 (Mumbai)**

**Rationale:**
- **Data Residency**: DPDP Act prefers India-local storage
- **Latency**: < 50ms for Indian users (vs 200+ms from Singapore)
- **Service Availability**: All required services (ECS, RDS, ElastiCache, S3, Secrets Manager, Cognito)
- **Cost**: Competitive pricing; no data transfer charges within region
- **Compliance**: AWS India meets RBI, MeitY guidelines

### 4.2 Production Sizing (Month 6 Projection)

| Service | Configuration | Monthly Cost (₹) | Annual (₹) |
|---------|---------------|------------------|------------|
| **ECS Fargate (API)** | 2 tasks × 2 vCPU/4GB, auto-scale 2–10 | ₹18,000 | ₹216,000 |
| **ECS Fargate (Streamlit)** | 1 task × 1 vCPU/2GB, auto-scale 1–5 | ₹4,500 | ₹54,000 |
| **ECS Fargate (Ingest Worker)** | 2 tasks × 2 vCPU/4GB, auto-scale 1–8 | ₹12,000 | ₹144,000 |
| **ECS Fargate (AI Worker)** | 2 tasks × 4 vCPU/8GB, auto-scale 1–6 | ₹24,000 | ₹288,000 |
| **RDS PostgreSQL** | db.r6g.xlarge (4 vCPU/32GB), Multi-AZ | ₹45,000 | ₹540,000 |
| **ElastiCache Redis** | cache.r6g.large (2 vCPU/13GB), Multi-AZ | ₹12,000 | ₹144,000 |
| **S3 Storage** | 500 GB (Standard + IA) | ₹1,500 | ₹18,000 |
| **CloudWatch Logs/Metrics** | 50 GB ingestion, 10 dashboards | ₹8,000 | ₹96,000 |
| **NAT Gateway** | 2 AZ × 45 GB/month | ₹6,000 | ₹72,000 |
| **Route 53 + ACM** | Hosted zone + certs | ₹500 | ₹6,000 |
| **Secrets Manager** | 50 secrets, 10k API calls | ₹400 | ₹4,800 |
| **Total Monthly** | | **₹131,900** | **₹1,582,800** |

### 4.3 Cost Optimization Levers

| Lever | Savings | Implementation |
|-------|---------|----------------|
| **Fargate Spot** | 30–50% on workers | Ingest/AI workers spot-eligible |
| **RDS Reserved Instances** | 30–40% | 1-year no-upfront after Month 3 |
| **S3 Intelligent Tiering** | 20–30% | Auto-move cold data to IA/Glacier |
| **CloudWatch Log Sampling** | 50% | Sample debug logs 10%; keep error/warn 100% |
| **Single-AZ Dev/Staging** | 50% | Non-prod environments |
| **Estimated Optimized Monthly** | **~₹85,000** | **35% reduction** |

### 4.4 Scaling Triggers (per ADR-014)

| Metric | Scale-Up Threshold | Scale-Down Threshold | Action |
|--------|-------------------|---------------------|--------|
| **API CPU** | > 70% 5-min avg | < 30% 15-min avg | Fargate task count ±1 |
| **API Memory** | > 80% | < 40% | Task count ±1 |
| **RDS CPU** | > 75% | < 40% | Instance class upgrade/downgrade |
| **RDS Connections** | > 80% max_connections | < 50% | Connection pool tuning / read replica |
| **Redis Memory** | > 80% | < 50% | Node type upgrade / TTL cleanup |
| **SQS Queue Depth** | > 100 jobs/queue | < 10 | Worker task count ±1 |

---

## 5. Security & Compliance Posture

### 5.1 Certifications & Attestations

| Standard | Status | Target |
|----------|--------|--------|
| **SOC 2 Type II** | Not started | Phase 3 (Year 2) |
| **ISO 27001** | Not started | Phase 3 (Year 2) |
| **PCI-DSS** | Via Razorpay (Level 1) | Inherited |
| **CERT-In Empanelment** | Required for India | Pre-launch |

### 5.2 Vulnerability Management

| Layer | Tool | Frequency |
|-------|------|-----------|
| **Dependencies** | GitHub Dependabot + Trivy | Every PR + daily |
| **Container Images** | Trivy + Amazon ECR scanning | Every build |
| **Infrastructure** | Checkov (Terraform) | Every PR |
| **Runtime** | AWS Inspector / GuardDuty | Continuous |
| **Penetration Test** | External firm | Annual (post-MVP) |

### 5.3 Incident Response (DPDP §10)

| Phase | Action | Owner | SLA |
|-------|--------|-------|-----|
| **Detect** | GuardDuty, CloudWatch alarms, user reports | SRE | < 15 min |
| **Triage** | Severity classification (P0–P3) | SRE Lead | < 30 min |
| **Contain** | Revoke tokens, isolate resources, WAF rules | SRE | < 1 hour |
| **Assess** | Data impact analysis (PII exposed?) | Security + Legal | < 4 hours |
| **Notify** | DPB (72h), affected users (without undue delay) | DPO + Legal | < 72 hours |
| **Remediate** | Root cause fix, deploy, verify | Engineering | < 7 days |
| **Review** | Post-incident review, update runbooks | All | < 14 days |

---

## 6. Legal & Regulatory Checklist (Pre-Launch)

| Item | Status | Owner | Deadline |
|------|--------|-------|----------|
| **Company Incorporation** | ✅ Done | Founder | — |
| **GST Registration** | ✅ Done | Finance | — |
| **Terms of Service** | 📋 Draft v0.1 | Legal | Week 2 |
| **Privacy Policy (DPDP/GDPR)** | 📋 Draft v0.1 | Legal | Week 2 |
| **Cookie Policy** | 📋 Draft v0.1 | Legal | Week 3 |
| **Refund/Cancellation Policy** | 📋 Draft v0.1 | Legal + PM | Week 3 |
| **Razorpay Merchant Onboarding** | 📋 Pending | Finance | Week 2 |
| **Cognito Domain Setup** | 📋 Pending | Security | Week 1 |
| **SSL/TLS Certificates** | 📋 Pending | DevOps | Week 1 |
| **DPA with OpenAI** | ✅ Signed | Legal | — |
| **DPA with AWS** | ✅ Via AWS CA | Legal | — |
| **Sub-processor List** | 📋 Draft | Legal | Week 3 |
| **Data Retention Schedule** | 📋 Draft | Legal + Security | Week 3 |
| **Grievance Officer Appointment** | 📋 Pending | Founder | Week 4 |
| **CERT-In Incident Reporting** | 📋 Process defined | Security | Week 4 |

---

## 7. Open Decisions for Wave 0.8 Approval

| Decision | Options | Recommendation | Owner |
|----------|---------|----------------|-------|
| **D-050** | Final Pro price: ₹99 / ₹149 / ₹199 / Tiered | ₹149 (validated) or Tiered (₹99/₹199/₹399) | PM |
| **D-051** | Student discount: % off or fixed ₹ | 50% off (₹74) with .edu verification | PM |
| **D-052** | Annual billing at launch or Phase 2 | Phase 2 (simplifies MVP) | PM |
| **D-053** | Free trial for Pro: 7/14/30 days or none | 14 days (standard) | PM |
| **D-054** | Referral program at launch | Yes: 1 month free per referral (max 6) | Growth |
| **D-055** | CERT-In empanelment timeline | Start process Week 2; target pre-launch | Security |
| **D-056** | Penetration test before launch | Yes (lightweight) | Security |

---

## 8. Wave 0.8 Timeline (2 Weeks)

| Week | Focus | Deliverables |
|------|-------|--------------|
| **Week 1** | Pricing Validation + Legal Drafts | WTP survey results, pricing decision, ToS/Privacy Policy v1.0, Razorpay onboarding |
| **Week 2** | Compliance Hardening + Infra Sizing | DPDP compliance matrix, AWS Mumbai sizing, cost model, security runbooks, CERT-In process |

---

## 9. Acceptance Criteria for Wave 0.8

- [ ] Pricing hypothesis validated with survey data (n≥200)
- [ ] Final Pro price decided and documented
- [ ] Terms of Service v1.0 reviewed by legal
- [ ] Privacy Policy v1.0 covers DPDP/GDPR/CCPA
- [ ] Razorpay merchant account active; test transactions passing
- [ ] AWS Mumbai region configured; Terraform workspaces for dev/staging/prod
- [ ] Cost model documented with optimization levers
- [ ] DPDP compliance matrix complete with technical evidence mapping
- [ ] Incident response runbook drafted (72-hour breach notification)
- [ ] Grievance officer appointed; contact published
- [ ] CERT-In reporting process documented
- [ ] Traceability matrix updated with Wave 0.8 columns
- [ ] Risk register updated with Wave 0.8 risks
- [ ] check-docs.ps1 extended for Wave 0.8 required docs

---

## 10. Traceability to Requirements

| FR Group | Wave 0.8 Coverage |
|----------|-------------------|
| FR-PL-3 (Subscription tiers) | Pricing validation, Razorpay integration, tier limits |
| FR-PL-5 (Export/Delete) | DPDP data subject rights API, deletion certificates |
| FR-PL-7 (Email notifications) | Transactional emails for billing, compliance |
| NFR-4 (Security) | Encryption, RLS, audit logs, incident response |
| NFR-5 (Privacy) | DPDP/GDPR compliance matrix, consent management |
| NFR-7 (Cost) | AWS sizing, cost model, optimization levers |
| NFR-12 (Recoverability) | Backup strategy, RTO/RPO, DR runbook |