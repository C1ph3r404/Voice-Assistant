import pytest
from app.utils.stream_parser import ThinkTagFilter, SentenceChunker

def test_think_tag_filter_split_across_tokens():
    f = ThinkTagFilter(capture_thoughts=True)
    tokens = ["<th", "ink>", "User wants to know weather.", " </", "think>", "It's sunny today!"]
    
    clean_parts = []
    thought_parts = []
    
    for t in tokens:
        c, th = f.process_token(t)
        if c:
            clean_parts.append(c)
        if th:
            thought_parts.append(th)
            
    c_flush, th_flush = f.flush()
    if c_flush:
        clean_parts.append(c_flush)
    if th_flush:
        thought_parts.append(th_flush)
        
    full_clean = "".join(clean_parts).strip()
    full_thought = "".join(thought_parts).strip()
    
    assert full_clean == "It's sunny today!"
    assert "User wants to know weather." in full_thought
    assert "<think>" not in full_clean
    assert "</think>" not in full_clean

def test_think_tag_filter_no_tags():
    f = ThinkTagFilter()
    tokens = ["Hello, ", "how can ", "I help you today?"]
    clean = []
    for t in tokens:
        c, _ = f.process_token(t)
        clean.append(c)
    c_flush, _ = f.flush()
    clean.append(c_flush)
    
    assert "".join(clean) == "Hello, how can I help you today?"

def test_sentence_chunker():
    chunker = SentenceChunker(min_chunk_len=5)
    tokens = ["Hello there! ", "How are you ", "doing? ", "I'm doing great. Goodbye."]
    chunks = []
    for t in tokens:
        res = chunker.feed(t)
        chunks.extend(res)
    last = chunker.flush()
    if last:
        chunks.append(last)
        
    assert "Hello there!" in chunks
    assert any("How are you doing?" in c for c in chunks)
    assert any("I'm doing great." in c for c in chunks)
    assert any("Goodbye." in c for c in chunks)
