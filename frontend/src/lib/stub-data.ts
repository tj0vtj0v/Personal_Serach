export interface SearchResult {
  id: string;
  filename: string;
  path: string;
  fileType: string;           // 'image' | 'document' | 'code' | 'other'
  modifiedDate: string;       // ISO date string YYYY-MM-DD
  snippet: string;
  thumbnailUrl: string | null;
  score: number;
}

export const STUB_RESULTS: SearchResult[] = [
  {
    id: '1',
    filename: 'vacation-photo.jpg',
    path: 'D:/Photos/2024/vacation-photo.jpg',
    fileType: 'image',
    modifiedDate: '2024-07-15',
    snippet: 'Family vacation at the beach, sunset panorama.',
    thumbnailUrl: 'https://picsum.photos/seed/1/64/64',
    score: 0.97,
  },
  {
    id: '2',
    filename: 'project-notes.md',
    path: 'D:/Documents/work/project-notes.md',
    fileType: 'document',
    modifiedDate: '2025-11-03',
    snippet: 'Project kickoff notes: goals, stakeholders, timeline...',
    thumbnailUrl: null,
    score: 0.91,
  },
  {
    id: '3',
    filename: 'config.py',
    path: 'D:/Code/myproject/config.py',
    fileType: 'code',
    modifiedDate: '2026-01-20',
    snippet: 'DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///data.db")',
    thumbnailUrl: null,
    score: 0.85,
  },
];

export const STUB_ANSWER_A = `Based on your search, the most relevant files are vacation photos from 2024 and project notes from November. The beach photo matches visual similarity to your query. The project notes contain keyword matches in the first paragraph.`;

export const STUB_ANSWER_B = `From a chronological perspective, the most recently modified matching file is config.py (January 2026), followed by project-notes.md (November 2025). Older results include vacation photos from mid-2024. Consider filtering by date range to narrow results.`;
