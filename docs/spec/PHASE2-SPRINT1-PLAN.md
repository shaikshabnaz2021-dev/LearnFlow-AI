# Phase 2 Sprint 1 Implementation Plan
# Web/Article Import, Drive/Notion Import, EPUB/DOCX/PPTX Support

## Sprint Overview
- **Duration**: 2 weeks (10 working days)
- **Focus**: Expanded import capabilities beyond YouTube/PDF/text
- **PRD References**: FR-KB-9, FR-KB-10, FR-KB-11

## Sprint Goals
1. **Web/Article Import** - Extract content from URLs (articles, blogs, documentation)
2. **Google Drive Import** - OAuth + file download + extraction
3. **Notion Import** - OAuth + API integration + page/database extraction
4. **Document Formats** - EPUB, DOCX, PPTX extraction skills
5. **API Endpoints** - Unified import interface with progress tracking

## Day-by-Day Breakdown

### Week 1: Core Import Skills

#### Day 1-2: Web/Article Import Skill
- [ ] Create `extract_web` skill with trafilatura/readability
- [ ] Implement URL validation and metadata extraction
- [ ] Add article cleaning (boilerplate removal, content extraction)
- [ ] Handle paywalls, JavaScript-heavy sites, rate limiting
- [ ] Unit tests with golden fixtures

#### Day 3-4: Document Format Skills
- [ ] Create `extract_epub` skill (ebooklib/BeautifulSoup)
- [ ] Create `extract_docx` skill (python-docx)
- [ ] Create `extract_pptx` skill (python-pptx)
- [ ] Shared chunking/embedding pipeline integration
- [ ] Unit tests with sample files

#### Day 5: Skill Registry & Pipeline Integration
- [ ] Register new skills in skill registry
- [ ] Update ingestion pipeline to route by file type/URL
- [ ] Add MIME type detection and routing logic
- [ ] Integration tests for all new extractors

### Week 2: OAuth Integrations & API

#### Day 6-7: Google Drive Integration
- [ ] Implement `extract_gdrive` skill
- [ ] OAuth 2.0 flow with offline access
- [ ] File listing, download, MIME type handling
- [ ] Export Google Docs/Sheets/Slides to PDF/CSV
- [ ] Incremental sync support (modified time)
- [ ] Token refresh handling

#### Day 8-9: Notion Integration
- [ ] Implement `extract_notion` skill
- [ ] OAuth 2.0 with Notion API
- [ ] Page/database querying
- [ ] Block type handling (text, headings, code, tables, embeds)
- [ ] Recursive page traversal
- [ ] Incremental sync (last_edited_time)

#### Day 10: API Endpoints & Integration Tests
- [ ] Unified import API: `POST /api/v1/sources/import`
- [ ] Type-specific parameters (URL, file upload, OAuth tokens)
- [ ] Progress tracking via job status
- [ ] OAuth callback endpoints
- [ ] Integration tests for all import types
- [ ] Update OpenAPI spec

## Technical Specifications

### Skill Manifests
Each new skill needs:
- `skill.yaml` - metadata, I/O schemas, permissions, budgets
- `models.py` - Pydantic input/output models
- `extractor.py` - implementation with ModelGateway integration
- Golden evaluation fixtures

### OAuth Integration Pattern
Following `05-MCP-INTEGRATION-SPEC.md` §3:
- Provider-neutral `PaymentPort` pattern adapted for imports
- `TokenStorePort` for OAuth token storage
- Per-user, per-provider tokens with refresh
- Consent records with scopes

### Import Pipeline Flow
```
Import Request → Type Detection → Skill Selection → Extraction → Chunking → Embedding → Storage
                    ↓
              OAuth Flow (Drive/Notion) → Token Storage → Async Job → Progress Updates
```

## API Endpoints

### New Endpoints
| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/v1/sources/import` | Unified import (URL, file, OAuth) |
| GET | `/api/v1/sources/import/{job_id}/status` | Job progress |
| POST | `/api/v1/integrations/google-drive/connect` | OAuth initiate |
| GET | `/api/v1/integrations/google-drive/callback` | OAuth callback |
| POST | `/api/v1/integrations/notion/connect` | OAuth initiate |
| GET | `/api/v1/integrations/notion/callback` | OAuth callback |
| GET | `/api/v1/integrations` | List connected integrations |

### Request/Response Examples

**Import from URL:**
```json
POST /api/v1/sources/import
{
  "type": "web",
  "url": "https://example.com/article",
  "title": "Optional title"
}
```

**Import from Google Drive:**
```json
POST /api/v1/sources/import
{
  "type": "gdrive",
  "file_id": "1abc123",
  "access_token": "oauth_token"
}
```

**Import from Notion:**
```json
POST /api/v1/sources/import
{
  "type": "notion",
  "page_id": "notion_page_id",
  "access_token": "oauth_token"
}
```

## Dependencies to Add
```toml
# pyproject.toml additions
trafilatura = "1.6.0"
readability-lxml = "0.8.1"
ebooklib = "0.18"
python-docx = "1.1.0"
python-pptx = "0.6.23"
google-api-python-client = "2.100.0"
google-auth-oauthlib = "1.1.0"
notion-client = "2.2.0"
```

## Testing Strategy

### Unit Tests (per skill)
- Input validation
- Happy path with mocked external APIs
- Error handling (rate limits, auth failures, unsupported formats)
- Schema validation

### Golden Evaluation Fixtures
- `tests/fixtures/golden_sets/web_import.json` - 20 test URLs
- `tests/fixtures/golden_sets/drive_import.json` - 10 Drive files
- `tests/fixtures/golden_sets/notion_import.json` - 10 Notion pages
- `tests/fixtures/golden_sets/docx_import.json` - 10 DOCX files
- `tests/fixtures/golden_sets/epub_import.json` - 5 EPUB files
- `tests/fixtures/golden_sets/pptx_import.json` - 5 PPTX files

### Integration Tests
- End-to-end import flow for each type
- Cross-tenant isolation
- OAuth flow (mocked)
- Error handling and retry logic
- Rate limiting compliance

## Risks & Mitigations

| Risk | Mitigation |
|------|------------|
| Paywall/scraping blocks | Trafilatura fallback, user upload alternative |
| OAuth token expiration | Automatic refresh, user re-auth flow |
| Large file handling | Streaming download, chunked processing |
| Rate limiting (Drive/Notion) | Exponential backoff, quota monitoring |
| Format compatibility | Graceful degradation, format detection |

## Acceptance Criteria
- [ ] All 6 new skills registered and executable
- [ ] Import API handles all 6 types (web, gdrive, notion, epub, docx, pptx)
- [ ] OAuth flows work for Drive and Notion
- [ ] Cross-tenant isolation verified for all import types
- [ ] Golden evaluations pass for all new extractors
- [ ] API docs updated (OpenAPI)
- [ ] Integration tests pass in CI

## Success Metrics
- Import success rate > 95% for supported formats
- Average import time < 60s for typical documents
- OAuth success rate > 98%
- Cross-tenant isolation: 0 leaks in testing