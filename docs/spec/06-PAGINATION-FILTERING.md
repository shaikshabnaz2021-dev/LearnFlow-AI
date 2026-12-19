# 06 — LearnFlow AI — Pagination & Filtering Strategy

- **Status:** Wave 0.6 — Draft
- **Version:** 0.1
- **Dependencies:** 06-API-RESOURCE-DESIGN.md, NFR-1, NFR-14, FR-KB-7, FR-LA

## 1. Pagination Design

### 1.1 Cursor-Based Pagination (Primary)

Cursor-based pagination is used for all collection endpoints. It provides:
- Consistent performance regardless of page depth
- No offset drift when items are inserted/deleted
- Efficient keyset pagination using indexed columns

#### Request Parameters

| Parameter | Type | Default | Max | Description |
|-----------|------|---------|-----|-------------|
| `cursor` | string (opaque) | null | — | Base64-encoded cursor for next page |
| `limit` | integer | 20 | 100 | Page size |
| `sort` | string | `-created_at` | — | Sort field with optional `-` prefix |

#### Cursor Format

```
cursor = base64_encode(json_encode({
    "values": [sort_value, tiebreaker_id],
    "direction": "next" | "prev"
}))
```

Example cursor for `sort=-created_at`:
```json
{"values": ["2026-12-18T10:30:00Z", "550e8400-e29b-41d4-a716-446655440000"], "direction": "next"}
```

#### Response Format

```json
{
  "items": [...],
  "pagination": {
    "next_cursor": "eyJ2YWx1ZXMiOiBbIjIwMjYtMTItMThUMTA6MzA6MDBaIiwgIjU1MGU4NDAwLWUyOWItNDFkNC1hNzE2LTQ0NjY1NTQ0MDAwMCJdLCAiZGlyZWN0aW9uIjogIm5leHQifQ==",
    "prev_cursor": null,
    "limit": 20,
    "has_more": true
  }
}
```

#### Response Headers

```
Link: <https://api.example.com/api/v1/sources?cursor=eyJ2...&limit=20>; rel="next"
X-Total-Count: 150
```

### 1.2 Cursor Implementation (SQL)

```sql
-- For sort = -created_at (descending)
-- Next page: where (created_at, id) < (cursor_created_at, cursor_id)
-- Prev page: where (created_at, id) > (cursor_created_at, cursor_id) ORDER BY created_at ASC, id ASC LIMIT 20

-- Generic pattern using row constructor comparison
SELECT * FROM sources
WHERE user_id = $user_id
  AND (created_at, id) < ($cursor_created_at, $cursor_id)
ORDER BY created_at DESC, id DESC
LIMIT $limit + 1  -- +1 to detect has_more
```

### 1.3 Sort Options per Resource

| Resource | Default Sort | Allowed Sort Fields |
|----------|--------------|---------------------|
| `/sources` | `-created_at` | `created_at`, `updated_at`, `title`, `status`, `type` |
| `/concepts` | `-updated_at` | `updated_at`, `name`, `mastery_score`, `created_at` |
| `/notes` | `-updated_at` | `updated_at`, `title`, `created_at`, `version` |
| `/memory/cards` | `fsrs_due` | `fsrs_due`, `created_at`, `status`, `fsrs_difficulty` |
| `/memory/reviews` | `-reviewed_at` | `reviewed_at`, `rating` |
| `/plans` | `-created_at` | `created_at`, `start_date`, `name`, `status` |
| `/plan-items` | `scheduled_start` | `scheduled_start`, `priority`, `status` |
| `/sessions` | `-started_at` | `started_at`, `ended_at`, `session_type` |
| `/exercises` | `-created_at` | `created_at`, `difficulty`, `exercise_type` |
| `/analytics/events` | `-occurred_at` | `occurred_at`, `event_type` |
| `/jobs` | `-queued_at` | `queued_at`, `started_at`, `status`, `job_type` |

### 1.4 First Page Total Count

For the first page only (no cursor), include `X-Total-Count` header with approximate count:
- Use `pg_class.reltuples` for fast estimate on large tables
- Exact count for tables < 10K rows

```sql
-- Fast approximate count
SELECT reltuples::bigint FROM pg_class WHERE relname = 'sources';

-- Exact count for small tables
SELECT COUNT(*) FROM sources WHERE user_id = $user_id;
```

---

## 2. Filtering Design

### 2.1 Filter Syntax (RQL-Inspired)

Filters use bracket notation for field and operator:

```
GET /api/v1/sources?filter[status]=ready&filter[created_at][gte]=2026-01-01
```

#### Operators

| Operator | Suffix | SQL Equivalent | Example |
|----------|--------|----------------|---------|
| Equal | (none) | `field = value` | `filter[status]=ready` |
| Not equal | `[ne]` | `field != value` | `filter[status][ne]=failed` |
| Greater than | `[gt]` | `field > value` | `filter[duration_seconds][gt]=3600` |
| Greater or equal | `[gte]` | `field >= value` | `filter[created_at][gte]=2026-01-01` |
| Less than | `[lt]` | `field < value` | `filter[duration_seconds][lt]=600` |
| Less or equal | `[lte]` | `field <= value` | `filter[created_at][lte]=2026-12-31` |
| In list | `[in]` | `field IN (...)` | `filter[type][in]=youtube,pdf` |
| Not in list | `[nin]` | `field NOT IN (...)` | `filter[status][nin]=failed,queued` |
| Contains (text) | `[contains]` | `field ILIKE %value%` | `filter[title][contains]=machine learning` |
| Starts with | `[startswith]` | `field ILIKE value%` | `filter[title][startswith]=intro` |
| Ends with | `[endswith]` | `field ILIKE %value` | `filter[title][endswith]=guide` |
| Range | `[range]` | `field BETWEEN a AND b` | `filter[duration_seconds][range]=600,3600` |
| Is null | `[is_null]` | `field IS NULL` | `filter[completed_at][is_null]=true` |
| Is not null | `[is_not_null]` | `field IS NOT NULL` | `filter[completed_at][is_not_null]=true` |

#### Multiple Values

Comma-separated for `in`, `nin`, `range`:
```
filter[type][in]=youtube,pdf,text
filter[duration_seconds][range]=600,3600
```

#### Multiple Filters (AND Logic)

```
filter[status]=ready&filter[type][in]=youtube,pdf&filter[created_at][gte]=2026-01-01
```
All filters combined with `AND`.

### 2.2 Filterable Fields per Resource

| Resource | Filterable Fields |
|----------|-------------------|
| `/sources` | `type`, `status`, `language`, `created_at`, `updated_at`, `completed_at`, `title` |
| `/concepts` | `mastery_score`, `source_id`, `created_at`, `updated_at`, `name` |
| `/notes` | `source_id`, `version`, `created_at`, `updated_at` |
| `/memory/cards` | `status`, `concept_id`, `source_id`, `fsrs_due`, `fsrs_difficulty`, `card_type` |
| `/memory/reviews` | `rating`, `reviewed_at`, `card_id` |
| `/plans` | `status`, `start_date`, `end_date`, `created_at` |
| `/plan-items` | `item_type`, `status`, `priority`, `concept_id`, `source_id`, `scheduled_start` |
| `/sessions` | `session_type`, `concept_id`, `plan_item_id`, `started_at`, `ended_at` |
| `/exercises` | `exercise_type`, `difficulty`, `concept_id`, `created_at` |
| `/exercise-attempts` | `exercise_id`, `attempted_at` |
| `/analytics/events` | `event_type`, `occurred_at` |
| `/jobs` | `job_type`, `status`, `queued_at`, `started_at`, `completed_at` |

### 2.3 Filter Implementation (SQL)

```python
# Pseudocode for filter parsing
def build_filter_query(base_query, filters: dict, allowed_fields: set):
    for field, value in filters.items():
        if field not in allowed_fields:
            raise ValidationError(f"Filter field '{field}' not allowed")
        
        if isinstance(value, dict):
            # Operator syntax: filter[field][op]=value
            for op, op_value in value.items():
                base_query = apply_operator(base_query, field, op, op_value)
        else:
            # Simple equality: filter[field]=value
            base_query = base_query.where(getattr(Model, field) == value)
    
    return base_query

def apply_operator(query, field, op, value):
    column = getattr(Model, field)
    if op == 'ne':
        return query.where(column != value)
    elif op == 'gt':
        return query.where(column > value)
    elif op == 'gte':
        return query.where(column >= value)
    elif op == 'lt':
        return query.where(column < value)
    elif op == 'lte':
        return query.where(column <= value)
    elif op == 'in':
        return query.where(column.in_(value.split(',')))
    elif op == 'nin':
        return query.where(~column.in_(value.split(',')))
    elif op == 'contains':
        return query.where(column.ilike(f'%{value}%'))
    elif op == 'startswith':
        return query.where(column.ilike(f'{value}%'))
    elif op == 'endswith':
        return query.where(column.ilike(f'%{value}'))
    elif op == 'range':
        low, high = value.split(',')
        return query.where(column.between(low, high))
    elif op == 'is_null':
        return query.where(column.is_(None)) if value.lower() == 'true' else query.where(column.is_not(None))
    elif op == 'is_not_null':
        return query.where(column.is_not(None)) if value.lower() == 'true' else query.where(column.is_(None))
    else:
        raise ValidationError(f"Unknown operator: {op}")
```

---

## 3. Field Selection (Sparse Fields)

### 3.1 Syntax

```
GET /api/v1/sources?fields=id,title,status,created_at
GET /api/v1/sources?fields=id,title&fields[notes]=id,content_md
```

### 3.2 Nested Field Selection

For resources with nested objects:
```
GET /api/v1/sources?fields=id,title&include=notes&fields[notes]=id,content_md,version
```

### 3.3 Implementation

```python
def apply_field_selection(query, fields_param: str, model: type):
    if not fields_param:
        return query  # Return all fields
    
    requested_fields = fields_param.split(',')
    # Validate against allowed fields
    allowed = get_allowed_fields(model)
    invalid = set(requested_fields) - allowed
    if invalid:
        raise ValidationError(f"Invalid fields: {invalid}")
    
    # Use load_only for SQLAlchemy
    return query.options(load_only(*requested_fields))
```

---

## 4. Search Endpoint (`/api/v1/search`)

### 4.1 Full-Text + Semantic Search

```yaml
POST /api/v1/search
Content-Type: application/json

{
  "query": "machine learning fundamentals",
  "mode": "hybrid",  # hybrid | vector | fts
  "filters": {
    "type": ["pdf", "youtube"],
    "created_at": {"gte": "2026-01-01"}
  },
  "limit": 10,
  "cursor": null
}
```

### 4.2 Response

```json
{
  "items": [
    {
      "type": "source",
      "id": "uuid",
      "title": "ML Fundamentals Lecture",
      "source_type": "youtube",
      "score": 0.92,
      "highlights": ["...machine learning...", "...fundamentals of..."],
      "matched_fields": ["title", "content"]
    },
    {
      "type": "concept",
      "id": "uuid",
      "name": "Gradient Descent",
      "mastery_score": 0.75,
      "score": 0.88,
      "source_count": 3
    }
  ],
  "pagination": {...}
}
```

---

## 5. Performance Considerations

### 5.1 Index Requirements

All filterable fields MUST have appropriate indexes:
- Equality filters: B-tree index
- Range filters: B-tree index
- Text contains: GIN index with `pg_trgm` or FTS
- JSONB filters: GIN index on JSONB column

### 5.2 Query Plan Optimization

```sql
-- Example: Filtered, sorted, paginated query
EXPLAIN ANALYZE
SELECT * FROM sources
WHERE user_id = '550e8400-e29b-41d4-a716-446655440000'
  AND status = 'ready'
  AND type IN ('youtube', 'pdf')
  AND created_at >= '2026-01-01'
ORDER BY created_at DESC, id DESC
LIMIT 21;

-- Expected: Index Scan on idx_sources_user_status_type_created
```

### 5.3 Cursor Encoding/Decoding

```python
import base64
import json
from typing import Optional, Tuple, Any

def encode_cursor(values: list, direction: str = "next") -> str:
    data = {"values": values, "direction": direction}
    return base64.urlsafe_b64encode(json.dumps(data).encode()).decode()

def decode_cursor(cursor: str) -> Tuple[list, str]:
    data = json.loads(base64.urlsafe_b64decode(cursor.encode()).decode())
    return data["values"], data["direction"]
```

---

## 6. API Client Usage Examples

### 6.1 JavaScript/TypeScript Client

```typescript
// Paginated list with filters
async function listSources(filters: SourceFilters = {}, cursor?: string) {
  const params = new URLSearchParams();
  params.set('limit', '20');
  if (cursor) params.set('cursor', cursor);
  
  Object.entries(filters).forEach(([key, value]) => {
    if (typeof value === 'object') {
      Object.entries(value).forEach(([op, val]) => {
        params.set(`filter[${key}][${op}]`, val);
      });
    } else {
      params.set(`filter[${key}]`, value);
    }
  });
  
  const response = await fetch(`/api/v1/sources?${params}`, {
    headers: { 'Authorization': `Bearer ${token}` }
  });
  
  return response.json();
}

// Usage
const page1 = await listSources({ status: 'ready', type: { in: 'youtube,pdf' } });
const page2 = await listSources({ status: 'ready' }, page1.pagination.next_cursor);
```

### 6.2 Python Client

```python
async def list_sources(
    self,
    filters: dict = None,
    cursor: str = None,
    limit: int = 20,
    sort: str = "-created_at",
    fields: list = None
) -> PaginatedResponse[Source]:
    params = {"limit": limit, "sort": sort}
    if cursor:
        params["cursor"] = cursor
    
    if filters:
        for key, value in filters.items():
            if isinstance(value, dict):
                for op, val in value.items():
                    params[f"filter[{key}][{op}]"] = val
            else:
                params[f"filter[{key}]"] = value
    
    if fields:
        params["fields"] = ",".join(fields)
    
    return await self._get("/sources", params=params)
```

---

## 7. Edge Cases & Error Handling

| Scenario | Response |
|----------|----------|
| Invalid cursor format | 400 Bad Request, `error_code: invalid_cursor` |
| Cursor expired (data changed significantly) | 400 Bad Request, `error_code: cursor_expired`; client should restart from first page |
| Limit > 100 | 400 Bad Request, `error_code: limit_exceeded` |
| Invalid filter field | 400 Bad Request, `error_code: invalid_filter_field` |
| Invalid filter operator | 400 Bad Request, `error_code: invalid_filter_operator` |
| Sort field not allowed | 400 Bad Request, `error_code: invalid_sort_field` |
| No results | 200 OK, empty items array, `has_more: false` |

---

## 8. Migration from Offset Pagination

If any legacy clients use offset pagination:
- Support `offset` and `limit` as deprecated parameters
- Return `Deprecation` header
- Log usage for migration tracking
- Remove after 6 months

```python
# Deprecated offset support
if "offset" in params:
    warnings.warn("Offset pagination deprecated; use cursor-based pagination", DeprecationWarning)
    # Convert to cursor internally or use OFFSET (with performance warning)
```