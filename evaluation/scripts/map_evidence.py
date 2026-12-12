import json
from backend.app.db.session import engine
from sqlalchemy import text

# Load pilot dataset
with open('evaluation/datasets/pilot_v1.json', 'r') as f:
    pilot = json.load(f)

# Paper key to actual ID mapping
paper_key_to_id = {
    'qasper': '174197a6-3a61-40de-a554-39b96c6b9ca3',
    'paperqa': 'a85c69e3-9358-469c-9244-d878e4108260',
}

with engine.connect() as conn:
    # Get all chunks with text for both papers
    for paper_key, paper_id in paper_key_to_id.items():
        result = conn.execute(text('''
            SELECT chunk_index, section, page_start, page_end, text 
            FROM chunks 
            WHERE paper_id = :pid 
            ORDER BY chunk_index
        '''), {'pid': paper_id})
        
        chunks = []
        for row in result:
            chunks.append({
                'chunk_index': row.chunk_index,
                'section': row.section,
                'page_start': row.page_start,
                'page_end': row.page_end,
                'text': row.text,
            })
        print(f'{paper_key} (id={paper_id}): {len(chunks)} chunks')
        # Store for mapping
        if paper_key == 'qasper':
            qasper_chunks = chunks
        else:
            paperqa_chunks = chunks

# Function to find matching chunk for a gold evidence anchor
def find_matching_chunk(chunks, paper_key, pdf_page, section, text_anchor):
    # First try exact page + section match
    candidates = []
    for c in chunks:
        if c['page_start'] <= pdf_page <= c['page_end']:
            if section and c['section'] and section.lower() in c['section'].lower():
                candidates.append(c)
            elif not section:
                candidates.append(c)
    
    # If no candidates with section, try just page
    if not candidates:
        for c in chunks:
            if c['page_start'] <= pdf_page <= c['page_end']:
                candidates.append(c)
    
    # Find best match by text anchor
    best = None
    best_score = 0
    for c in candidates:
        if text_anchor in c['text']:
            return c
        # Partial match scoring
        anchor_words = text_anchor.lower().split()
        text_lower = c['text'].lower()
        matches = sum(1 for w in anchor_words if w in text_lower)
        if matches > best_score:
            best_score = matches
            best = c
    
    return best

# Map gold evidence
evidence_mapping = {}

for q in pilot['questions']:
    qid = q['question_id']
    evidence_mapping[qid] = []
    
    for ge in q['gold_evidence']:
        paper_key = ge['paper_key']
        paper_id = paper_key_to_id[paper_key]
        chunks = qasper_chunks if paper_key == 'qasper' else paperqa_chunks
        
        match = find_matching_chunk(
            chunks, paper_key, 
            ge['pdf_page'], 
            ge.get('section'), 
            ge['text_anchor']
        )
        
        if match:
            # Get chunk_id from database
            with engine.connect() as conn:
                result = conn.execute(text('SELECT id FROM chunks WHERE paper_id = :pid AND chunk_index = :ci'), 
                                    {'pid': paper_id, 'ci': match['chunk_index']})
                row = result.fetchone()
                chunk_id = str(row[0]) if row else None
            
            evidence_mapping[qid].append({
                'gold_evidence': ge,
                'matched_chunk_index': match['chunk_index'],
                'matched_chunk_id': chunk_id,
                'matched_section': match['section'],
                'matched_pages': (match['page_start'], match['page_end']),
                'anchor_found_in_text': ge['text_anchor'] in match['text'],
            })
        else:
            evidence_mapping[qid].append({
                'gold_evidence': ge,
                'matched_chunk_index': None,
                'matched_chunk_id': None,
                'error': 'Could not locate anchor in stored chunks',
            })

# Save mapping
with open('evaluation/results/gold_evidence_mapping.json', 'w') as f:
    json.dump(evidence_mapping, f, indent=2)

# Print summary
print('Gold Evidence Mapping Summary:')
for qid, mappings in evidence_mapping.items():
    print(f'{qid}: {len(mappings)} evidence items')
    for m in mappings:
        if m['matched_chunk_id']:
            print(f'  OK: chunk {m["matched_chunk_index"]} (id={m["matched_chunk_id"][:8]}), anchor_found={m["anchor_found_in_text"]}')
        else:
            print(f'  MISSING: {m["error"]}')
            print(f'    gold: page={m["gold_evidence"]["pdf_page"]}, section={m["gold_evidence"].get("section")}, anchor={m["gold_evidence"]["text_anchor"][:50]}')