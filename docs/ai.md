# AI-Assisted Analysis

Migration Lens is a **deterministic data validation engine**. AI is an **optional advisory layer**.

AI never replaces deterministic reconciliation and never independently determines whether a
migration passes or fails.

---

## The Boundary

```
Deterministic Validation
        │
        ▼
  Structured Results
        │
        ├──────────────────────┐
        │                      │
        ▼                      ▼
    Reports            AI Analysis Layer
                              │
                              ▼
                        AI Provider
                              │
                  ┌───────────┼───────────┐
                  ▼           ▼           ▼
              Root Cause   Suggestions  Explanations
```

The following remain **deterministic and authoritative** regardless of AI state:

- Record matching
- Composite-key generation
- Duplicate detection
- Missing/extra detection
- Field comparison
- Transformation execution
- Data-quality validation
- Relationship validation
- PASS/FAIL determination
- Result aggregation

---

## AI Modes

### OFF (default)

```yaml
ai:
  enabled: false
```

No AI calls. The framework operates entirely without AI.

### ASSISTED

```yaml
ai:
  enabled: true
  mode: assisted
```

AI only runs when explicitly requested by the user:
- "Explain this mismatch"
- "Analyze failures"
- "Suggest transformation"
- "Suggest field mapping"

### AUTOMATIC

```yaml
ai:
  enabled: true
  mode: automatic
  triggers:
    mismatch_threshold: 100   # AI auto-runs when mismatches exceed this
```

AI automatically analyzes significant validation results according to configured thresholds.

---

## What AI Can Help With

### Mismatch Clustering

Groups large numbers of mismatches into likely common causes:

```
10,000 mismatches

4,820  Status transformation       (source "A" → target "Active")
2,140  Date normalization           (different date formats)
1,730  Whitespace normalization     (trailing spaces)
  820  Relationship/lookup issues   (changed IDs)
  310  Possible truncation          (text cut off at 255 chars)
  180  Encoding anomalies           (special characters)
```

The underlying mismatch counts remain deterministic. AI only labels the clusters.

### Root-Cause Analysis

AI analyzes representative mismatch samples and suggests likely causes:

```
Source: 9876543210
Target: +91-9876543210

AI suggestion:
The target appears to normalize Indian phone numbers into
an international representation.

Suggested action:
Add an explicit phone normalization rule.

Confidence: 94%
```

### Transformation Suggestions

Repeated patterns can be converted into proposed transformation rules:

```yaml
# AI-generated suggestion (requires human approval before use)
transformations:
  Status:
    A: Active
    I: Inactive
    P: Pending
```

### Schema Mapping Suggestions

```
fname       → FirstName
lname       → LastName
dob         → DateOfBirth
mobile      → Phone
email_addr  → Email
status_cd   → Status
```

Mappings require human approval.

### Data-Quality Rule Suggestions

AI identifies recurring patterns and suggests additional validation rules:
- Date normalization needed
- Phone normalization needed
- Email validation
- Enumeration validation

### Natural-Language Explanations

Users can request: "Explain this mismatch"

Response includes:
- Likely explanation
- Evidence used
- Confidence score
- Suggested action
- Provider and model used
- Whether human approval is required

### Migration-Run Analysis

AI can compare results across multiple migration runs:

```
Run #1: 72 mismatches
Run #2: 41 mismatches
Run #3: 9 mismatches

The remaining failures are primarily associated
with phone-number normalization.
```

---

## Human Approval Workflow

AI-generated configuration changes are **never applied automatically**.

```
AI Suggestion

Status transformation
  A → Active
  I → Inactive
  P → Pending

Confidence: 98%
Provider: watsonx
Model: granite-3-3-8b

[Accept]  [Reject]  [Edit]
```

Only after explicit acceptance does the suggestion become a proposed configuration change.
Even then, the user must re-run deterministic validation with the new config.

```
AI suggestion
      ↓
Human review
      ↓
Configuration change
      ↓
Deterministic validation
      ↓
New deterministic result
```

---

## Cost-Aware Design

AI should never receive an entire migration dataset.

```
Large dataset
     ↓
Deterministic processing
     ↓
Mismatch clustering
     ↓
Statistical analysis
     ↓
Representative samples (configurable max)
     ↓
AI
```

Configurable limits:

```yaml
ai:
  limits:
    max_requests_per_run: 50
    max_samples_per_group: 10
    max_output_tokens: 2000
```

---

## Privacy

Migration Lens may process sensitive enterprise data.

Before sending any data to an AI provider:

1. **Field masking**: configured fields are replaced with tokens
   ```
   john.smith@example.com → EMAIL_001
   John Smith             → PERSON_001
   9876543210             → PHONE_001
   ```

2. **Sample limits**: only representative samples sent, never full datasets

3. **Excluded fields**: certain fields can be excluded from AI analysis entirely

Configuration:

```yaml
ai:
  privacy:
    masking: true
    excluded_fields:
      - SSN
      - Password
      - HealthInsuranceId
      - CreditCardNumber
```

Production data is **never** sent to an AI provider merely because AI is enabled.

---

## AI Result Schema

All AI responses are structured:

```json
{
  "analysis_type": "root_cause",
  "summary": "Target phone numbers appear to be normalized to international format.",
  "confidence": 0.94,
  "suggested_action": "Add an explicit phone normalization rule.",
  "evidence": ["9876543210 → +91-9876543210", "8765432109 → +91-8765432109"],
  "provider": "watsonx",
  "model": "granite-3-3-8b",
  "timestamp": "2025-01-15T10:30:00Z",
  "request_count": 1,
  "input_tokens": 420,
  "output_tokens": 180,
  "human_approved": false
}
```

AI results are **advisory**. They never overwrite deterministic validation results.

---

## Provider Configuration

### IBM watsonx.ai

```yaml
ai:
  enabled: true
  provider: watsonx
  model: granite-3-3-8b    # configurable — do not hardcode
```

Environment variables (never in YAML):

```bash
WATSONX_API_KEY=your-api-key
WATSONX_PROJECT_ID=your-project-id
WATSONX_URL=https://us-south.ml.cloud.ibm.com
WATSONX_MODEL_ID=ibm/granite-3-3-8b-instruct
```

### Local Provider

For self-hosted LLMs (Ollama, vLLM, etc.):

```yaml
ai:
  enabled: true
  provider: local
  endpoint: http://localhost:11434
  model: llama3
```

### Mock Provider

Used in all tests. No external API required. Returns deterministic fixture responses.

```yaml
ai:
  enabled: true
  provider: mock
```

All CI tests use the Mock provider. Tests must never require live IBM credentials.

---

## Audit Trail

Every AI analysis is recorded:

```json
{
  "run_id": "uuid",
  "provider": "watsonx",
  "model": "granite-3-3-8b",
  "analysis_type": "mismatch_cluster",
  "request_count": 3,
  "total_input_tokens": 1240,
  "total_output_tokens": 540,
  "timestamp": "2025-01-15T10:30:00Z",
  "confidence": 0.91,
  "human_approved": false,
  "approved_at": null,
  "approved_by": null
}
```

---

## AI Is Optional

Migration Lens is **fully functional without an AI provider**.

```
CSV/XLSX/SQL/API
       ↓
Migration Lens
       ↓
Deterministic results
       ↓
JSON / Excel / HTML
```

AI provides an additional layer for environments where it is available and desired.
The framework remains useful for environments where AI is unavailable, prohibited, or unnecessary.
