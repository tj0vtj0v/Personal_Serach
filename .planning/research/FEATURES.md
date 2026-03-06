# Feature Research

**Domain:** Personal RAG Search / Personal Knowledge Management
**Researched:** 2026-03-06
**Confidence:** MEDIUM (based on training data knowledge of RAG ecosystem, personal search tools like Khoj, Danswer/Onyx, AnythingLLM, Rewind, Recall, and general RAG pipeline best practices through early 2025; no live verification available)

## Feature Landscape

### Table Stakes (Users Expect These)

Features users assume exist. Missing these = product feels incomplete.

| Feature | Why Expected | Complexity | Notes |
|---------|--------------|------------|-------|
| Full-text search with keyword matching | Users expect basic search to "just work" before any AI features | LOW | Hybrid search (BM25 + vector) is standard; pure vector search misses exact matches |
| File crawling and indexing | Core premise of the product; without it, nothing works | MEDIUM | Must handle diverse file types: PDF, DOCX, XLSX, PPTX, TXT, MD, code files |
| Incremental indexing | Re-indexing everything on every scan is unacceptable at 10K+ files | MEDIUM | Track file hash + modified time; only re-embed changed files |
| Text extraction from documents | Users expect PDFs, Office docs, and code to be searchable | MEDIUM | Libraries like Apache Tika, textract, python-docx, openpyxl cover most formats |
| OCR for images and scanned PDFs | Many personal files are photos of documents, receipts, whiteboards | MEDIUM | Tesseract or EasyOCR for basic; PaddleOCR for better accuracy |
| Chunk-level retrieval with source attribution | Users must know WHERE information came from (file path, page) | MEDIUM | Every answer must link back to source file with enough context to locate it |
| Relevance-ranked results | Results must be ordered by relevance, not just returned as a flat list | MEDIUM | Reranking (cross-encoder) on top of initial vector retrieval is standard |
| Natural language query support | The whole point of RAG; users type questions, get answers | MEDIUM | Query embedding + retrieval + LLM generation pipeline |
| Search filters (file type, date, folder) | Users need to narrow results; pure semantic search is too broad alone | LOW | Metadata filtering on the vector store; standard in all search UIs |
| Basic web UI | Users need a usable interface; CLI-only is a non-starter for team use | MEDIUM | Search bar, results list, answer panel, filters sidebar |
| Source file links/paths in answers | Users need to open the original file; answers without sources are untrustworthy | LOW | Include clickable/copyable file paths in every response |
| Basic authentication | Even a small team needs login to prevent unauthorized access over network | LOW | Simple username/password or API key; not enterprise SSO |

### Differentiators (Competitive Advantage)

Features that set the product apart. Not required, but valuable.

| Feature | Value Proposition | Complexity | Notes |
|---------|-------------------|------------|-------|
| Face recognition search | "Find all photos of [person]" -- no competitor in self-hosted personal search does this well | HIGH | Requires face embedding pipeline (InsightFace/ArcFace), separate from text embeddings; need face tagging UI for labeling known people |
| Dual-perspective answers | Two different angles on every query reduces tunnel vision and surfaces nuance | MEDIUM | Generate two LLM responses with different system prompts or different retrieved context emphasis; unique to this project |
| Multimodal image understanding | LLM reasons about image content, not just OCR text -- "find photos of my kitchen renovation" | HIGH | Requires vision-capable local LLM (LLaVA, InternVL) or CLIP-style visual embeddings for retrieval |
| Relevance gate with web fallback | System knows when local files do not answer the query and falls back to web search | MEDIUM | Relevance scoring on retrieval before LLM generation; avoids hallucination from poor context; graceful degradation |
| Modular source connectors | Extensible beyond local filesystem to SharePoint, Confluence, Google Drive | HIGH | Plugin architecture with common interface; each connector handles auth, crawling, and content extraction |
| Inline image thumbnails in results | Visual context directly in search results -- users see the image, not just a file path | LOW | Generate and cache thumbnails during indexing; display inline in web UI |
| Cross-file synthesis | Answer questions that require combining information from multiple files | MEDIUM | Multi-chunk retrieval with LLM synthesis; most tools do this but doing it WELL (coherent, not repetitive) is hard |
| Visual similarity search | "Find images that look like this one" using CLIP or similar embeddings | HIGH | Separate visual embedding index; query by uploading an image |
| Smart file exclusion | Automatically skip git internals, IDE configs, node_modules, __pycache__, build artifacts | LOW | Pattern-based exclusion with sensible defaults; saves massive indexing time and noise |
| Hardware-adaptive inference | Automatically select model size/quantization based on available GPU (4070 Ti vs Jetson Xavier) | MEDIUM | Detect VRAM, select appropriate model variant; critical for the multi-hardware deployment target |

### Anti-Features (Commonly Requested, Often Problematic)

Features that seem good but create problems.

| Feature | Why Requested | Why Problematic | Alternative |
|---------|---------------|-----------------|-------------|
| Real-time file watching | "I want changes indexed immediately" | File watchers are unreliable across network drives, external drives, and OS boundaries; high CPU overhead; race conditions with files being written | Scheduled scans (every 15-60 min) with manual "re-index now" button |
| Storing file content in database | "Keep everything in one place for speed" | Doubles storage; stale copies when files change; licensing issues with some file formats; the files already exist on disk | Store embeddings + metadata + file path references only; read content at query time for LLM context |
| Multi-tenant permission isolation | "Different users should see different files" | Enormous complexity for ACL sync, permission inheritance, and security auditing; small trusted team does not need it | Basic auth with shared access; all team members see all indexed content |
| Video content indexing | "I have video files too" | Massive compute for transcription + frame extraction; storage for video embeddings explodes; diminishing returns for personal use | Defer entirely; index video filenames/metadata only if present |
| Chat history and conversation threads | "I want to continue previous searches" | Adds session management, storage, and UI complexity; personal search is typically stateless lookup, not extended conversation | Simple query history (last N searches) without full conversation threading |
| Custom embedding model training | "Fine-tune embeddings on my data" | Requires ML expertise, training infrastructure, and ongoing maintenance; general-purpose embeddings (e5, bge, nomic-embed) work well enough for personal files | Use high-quality pretrained embedding models; focus effort on chunking strategy instead |
| Mobile native app | "I want to search from my phone" | Two separate codebases to maintain; web UI works on mobile browsers | Responsive web UI that works on mobile; PWA if needed later |
| Plugin/extension marketplace | "Let users build and share connectors" | Premature for a small-team tool; security risks from third-party code; maintenance burden | Built-in connectors with a clean interface; document the interface for self-extension |

## Feature Dependencies

```
[File Crawling & Indexing]
    |--requires--> [Text Extraction (docs, code)]
    |--requires--> [OCR Extraction (images, scanned PDFs)]
    |--requires--> [Smart File Exclusion]
    |--produces--> [Chunk Embeddings in Vector DB]

[Chunk Embeddings in Vector DB]
    |--requires--> [Embedding Model Selection]
    |--enables---> [Vector Search / Retrieval]
    |--enables---> [Incremental Indexing]

[Vector Search / Retrieval]
    |--requires--> [Query Embedding]
    |--enhances--> [Reranking (cross-encoder)]
    |--enables---> [Natural Language Answers (LLM)]

[Natural Language Answers (LLM)]
    |--requires--> [Vector Search / Retrieval]
    |--requires--> [Local LLM Serving]
    |--enhances--> [Dual-Perspective Answers]
    |--enhances--> [Relevance Gate + Web Fallback]

[Face Recognition Search]
    |--requires--> [File Crawling (image files)]
    |--requires--> [Face Embedding Pipeline (InsightFace)]
    |--requires--> [Face Tagging UI]
    |--independent-of--> [Text Embedding Pipeline]

[Multimodal Image Understanding]
    |--requires--> [Vision-capable LLM (LLaVA/InternVL)]
    |--enhances--> [Natural Language Answers]
    |--independent-of--> [Face Recognition]

[Visual Similarity Search]
    |--requires--> [CLIP Embeddings for images]
    |--enhances--> [Multimodal Image Understanding]
    |--independent-of--> [Text Embedding Pipeline]

[Modular Source Connectors]
    |--requires--> [File Crawling (base interface)]
    |--extends---> [SharePoint, Confluence, Google Drive]

[Web UI]
    |--requires--> [Search API Backend]
    |--enables---> [Search Filters]
    |--enables---> [Inline Image Thumbnails]
    |--enables---> [Face Tagging UI]

[Relevance Gate + Web Fallback]
    |--requires--> [Vector Search / Retrieval]
    |--requires--> [Web Search API integration]
    |--enhances--> [Natural Language Answers]
```

### Dependency Notes

- **Face Recognition is independent of text search:** Face embeddings (128/512-dim vectors from InsightFace) are completely separate from text embeddings. They can be built in parallel but need their own storage and query path.
- **Multimodal image understanding requires a vision LLM:** This is a separate model from the text LLM. On constrained hardware (Jetson Xavier), running both simultaneously may not be feasible.
- **Relevance gate must exist before web fallback:** The system needs to score retrieval quality BEFORE generating an answer, not after. This ordering is critical.
- **Incremental indexing requires content hashing:** Must track file hashes to detect changes; depends on the crawling infrastructure being hash-aware from the start.
- **Dual-perspective answers depend on LLM serving:** This is purely a prompt engineering / generation strategy feature; low additional complexity once LLM generation works.
- **Visual similarity search conflicts with constrained hardware:** CLIP models need GPU memory alongside text embedding and LLM models; may need to be optional on Jetson Xavier.

## MVP Definition

### Launch With (v1)

Minimum viable product -- what's needed to validate the concept.

- [ ] File crawling with smart exclusion patterns -- the foundation; nothing works without it
- [ ] Text extraction for common file types (PDF, DOCX, XLSX, TXT, MD, code) -- covers 80%+ of personal files
- [ ] OCR for images and scanned PDFs -- too many personal files are images to skip this
- [ ] Local embedding with incremental updates -- must not re-index everything each run
- [ ] Hybrid search (vector + keyword) with reranking -- pure vector misses exact matches
- [ ] Basic LLM-generated answers with source attribution -- the core value proposition
- [ ] Search filters (file type, folder, date range) -- essential for narrowing results
- [ ] Web UI with results list and answer panel -- team needs a usable interface
- [ ] Basic authentication -- required for any networked deployment

### Add After Validation (v1.x)

Features to add once core search is working and proven useful.

- [ ] Relevance gate + web fallback -- add once you see queries that local files cannot answer
- [ ] Dual-perspective answers -- add once single-answer generation is reliable
- [ ] Inline image thumbnails -- add once image files are being indexed
- [ ] Face recognition (embedding + tagging + search) -- add once image pipeline is solid
- [ ] Hardware-adaptive model selection -- add once deploying to multiple hardware targets

### Future Consideration (v2+)

Features to defer until core product is validated and stable.

- [ ] Multimodal image understanding via vision LLM -- requires vision model support; defer until LLaVA/InternVL are stable enough for local serving
- [ ] Visual similarity search (CLIP) -- nice but not core; most personal search is text-based
- [ ] Modular source connectors (SharePoint, Confluence, Google Drive) -- defer until local filesystem search is excellent
- [ ] Cross-file synthesis for complex multi-document questions -- requires sophisticated retrieval and context management

## Feature Prioritization Matrix

| Feature | User Value | Implementation Cost | Priority |
|---------|------------|---------------------|----------|
| File crawling + text extraction | HIGH | MEDIUM | P1 |
| OCR extraction | HIGH | MEDIUM | P1 |
| Local embedding + vector DB | HIGH | MEDIUM | P1 |
| Incremental indexing | HIGH | MEDIUM | P1 |
| Hybrid search (vector + BM25) | HIGH | MEDIUM | P1 |
| Reranking | MEDIUM | LOW | P1 |
| LLM answer generation + sources | HIGH | MEDIUM | P1 |
| Search filters | MEDIUM | LOW | P1 |
| Web UI | HIGH | MEDIUM | P1 |
| Basic auth | MEDIUM | LOW | P1 |
| Smart file exclusion | MEDIUM | LOW | P1 |
| Relevance gate + web fallback | HIGH | MEDIUM | P2 |
| Dual-perspective answers | MEDIUM | LOW | P2 |
| Inline image thumbnails | MEDIUM | LOW | P2 |
| Face recognition search | HIGH | HIGH | P2 |
| Hardware-adaptive inference | MEDIUM | MEDIUM | P2 |
| Multimodal image understanding | MEDIUM | HIGH | P3 |
| Visual similarity search | LOW | HIGH | P3 |
| Source connectors (cloud) | MEDIUM | HIGH | P3 |
| Cross-file synthesis | MEDIUM | MEDIUM | P3 |

**Priority key:**
- P1: Must have for launch
- P2: Should have, add when possible
- P3: Nice to have, future consideration

## Competitor Feature Analysis

| Feature | Khoj (self-hosted) | Danswer/Onyx | AnythingLLM | Rewind.ai | Our Approach |
|---------|-------------------|--------------|-------------|-----------|--------------|
| Local file indexing | Yes (limited types) | Yes (connectors) | Yes (documents) | Yes (screen capture) | Yes -- broad file type support |
| OCR | Basic | No (text docs only) | No | Yes (screen OCR) | Yes -- first-class OCR pipeline |
| Face recognition | No | No | No | No | Yes -- unique differentiator |
| Multimodal search | Limited | No | No | Screenshot-based | Yes -- vision LLM + CLIP |
| Dual-perspective answers | No | No | No | No | Yes -- unique to this project |
| Web fallback | Yes (online mode) | No | No | No | Yes -- relevance-gated |
| Source connectors | GitHub, Notion | Slack, Confluence, Google Drive, many more | Upload-based | macOS only, automatic | Modular plugin system |
| Self-hosted | Yes | Yes | Yes | No (cloud) | Yes -- local-first |
| Hardware flexibility | CPU/GPU | Server-grade | CPU/GPU | macOS only | Windows PC, Jetson, VPS |
| Search filters | Basic | Yes | Basic | Timeline-based | Yes -- type, date, folder |
| Hybrid search | Yes | Yes | Vector only | Proprietary | Yes -- BM25 + vector |
| Image thumbnails | No | No | No | Yes (screenshots) | Yes -- inline in results |

### Competitor Insights

- **Khoj** is the closest competitor in spirit (self-hosted, personal AI). It supports chat-style interaction but has limited file type support and no image/face features.
- **Danswer/Onyx** is enterprise-focused with excellent connector ecosystem but targets teams/organizations, not personal files. Heavy infrastructure requirements.
- **AnythingLLM** focuses on document chat (upload files, ask questions) but lacks crawling/indexing -- users must manually upload documents.
- **Rewind.ai** captures everything on screen (macOS only, cloud-dependent) -- different paradigm entirely, not self-hosted.
- **Key gap in market:** No self-hosted tool combines text search + OCR + face recognition + multimodal understanding + web fallback. This is where PersonalSearch differentiates.

## Sources

- Training data knowledge of Khoj, Danswer/Onyx, AnythingLLM, Rewind.ai feature sets (as of early 2025)
- Training data knowledge of RAG pipeline best practices, embedding models, and retrieval patterns
- Note: Live web verification was unavailable; competitor features may have changed. Confidence is MEDIUM.

---
*Feature research for: Personal RAG Search / Personal Knowledge Management*
*Researched: 2026-03-06*
