# Traceability Matrix — LearnFlow AI

Chain: `PRD FR-ID → Jira Epic/Story → Figma screen → API endpoint → DB table → Test case → Release`

**Wave 0.2 addition: FR-ID → ADR mapping** (architecture decisions each requirement depends on). Later columns populate in Waves 0.6–0.9.

| FR group | Lifecycle stage | Governing ADRs (decision IDs) | Jira story | Figma screen | API endpoint(s) | DB table(s) | Test case(s) |
|----------|-----------------|-------------------------------|------------|---------------|------------------|------------|--------------|
| FR-KB-1..11 (Discover; 9-11 are P2) | Discover | ADR-001 (D-017), ADR-002 (D-018), ADR-003 (D-019), ADR-006 (D-022), ADR-007 (D-023); ingest flow per 03-SYSTEM-ARCHITECTURE §5.1, D-031 | (Wave 0.8) | (Wave 0.7) | (Wave 0.6) | (Wave 0.6) | (Wave 0.9) |
| FR-KE-1..7 (Understand; 7 is P2) | Understand | ADR-004 (D-020), ADR-005 (D-021), ADR-012 (D-028), ADR-003 (D-019); RAG pipeline + agent graphs per 04-AI-RAG-ARCHITECTURE §C/§A, skills S1–S5 (14-AGENT-SKILLS-CATALOG), D-033 | | | | | |
| FR-VS-1..5 (Visualize — **P1**) | Visualize | ADR-004, ADR-005, ADR-011 (D-027); skills S11–S12 (14-AGENT-SKILLS-CATALOG), 04-AI-RAG-ARCHITECTURE §A (Visual Agent, P1 activation per D-034) | | | | | |
| FR-SC-1..7 (Plan) | Plan | ADR-001 (determinism), ADR-004, ADR-006; scheduling flow per 03-SYSTEM-ARCHITECTURE §5.4, D-032 | | | | | |
| FR-MC-1..6 (Remember) | Remember | ADR-001 (FSRS domain), ADR-012 (skills), ADR-003; memory pipeline per 04-AI-RAG-ARCHITECTURE §F, skills S6–S8 (14-AGENT-SKILLS-CATALOG), D-034 | | | | | |
| FR-AC-1..5 (Apply — **P1**) | Apply | ADR-004, ADR-005, ADR-012; skills S13–S14 (14-AGENT-SKILLS-CATALOG), 04-AI-RAG-ARCHITECTURE §A/§F (P1 activation per D-034) | | | | | |
| FR-LA-1..6 (Improve) | Improve | ADR-010 (D-026), ADR-003 | | | | | |
| FR-PL-1..9 (Cross-cutting) | All | ADR-007, ADR-008 (D-024), ADR-009 (D-025), ADR-013 (D-029, incl. token store; 05-MCP-INTEGRATION-SPEC §3), ADR-003 (RLS), ADR-014 (D-030) | | | | | |

**MVP/P1 separation check (Wave 0.2):** FR-VS-* and FR-AC-1..3 are P1; FR-LA-2/3/4 core items are MVP; expanded analytics items are P1. Matches PRD v0.4 §4.3, §4.6, §6.1, §3.1, §14.
