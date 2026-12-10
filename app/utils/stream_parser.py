import re
from typing import AsyncGenerator, Generator, List, Optional, Tuple

class ThinkTagFilter:
    """
    Streaming filter that removes <think>...</think> blocks from token streams.
    Can also capture thinking content separately.
    Handles tag boundaries split across multiple tokens (e.g. '<th' + 'ink>').
    """

    def __init__(self, capture_thoughts: bool = True):
        self.capture_thoughts = capture_thoughts
        self.in_think_block = False
        self.buffer = ""
        self.think_buffer = ""
        self.OPEN_TAG = "<think>"
        self.CLOSE_TAG = "</think>"

    def process_token(self, token: str) -> Tuple[str, str]:
        """
        Process an incoming token.
        Returns a tuple of (clean_text, thought_text).
        Either or both may be empty string.
        """
        self.buffer += token
        clean_out = []
        thought_out = []

        while self.buffer:
            if not self.in_think_block:
                # Look for opening tag or partial opening tag
                open_pos = self.buffer.find(self.OPEN_TAG)
                if open_pos != -1:
                    # Everything before OPEN_TAG is clean text
                    clean_out.append(self.buffer[:open_pos])
                    self.buffer = self.buffer[open_pos + len(self.OPEN_TAG):]
                    self.in_think_block = True
                else:
                    # Check if buffer ends with a potential prefix of OPEN_TAG: '<', '<t', '<th', ...
                    potential_prefix_len = 0
                    for i in range(1, min(len(self.OPEN_TAG), len(self.buffer) + 1)):
                        suffix = self.buffer[-i:]
                        if self.OPEN_TAG.startswith(suffix):
                            potential_prefix_len = i

                    if potential_prefix_len > 0:
                        # Emit everything except the potential prefix
                        emit_part = self.buffer[:-potential_prefix_len]
                        self.buffer = self.buffer[-potential_prefix_len:]
                        if emit_part:
                            clean_out.append(emit_part)
                        break
                    else:
                        # No tag prefix, emit entire buffer
                        clean_out.append(self.buffer)
                        self.buffer = ""
            else:
                # Currently inside <think>
                close_pos = self.buffer.find(self.CLOSE_TAG)
                if close_pos != -1:
                    thought_content = self.buffer[:close_pos]
                    if self.capture_thoughts:
                        thought_out.append(thought_content)
                    self.buffer = self.buffer[close_pos + len(self.CLOSE_TAG):]
                    self.in_think_block = False
                else:
                    # Check if buffer ends with a potential prefix of CLOSE_TAG: '<', '</', '</t', ...
                    potential_prefix_len = 0
                    for i in range(1, min(len(self.CLOSE_TAG), len(self.buffer) + 1)):
                        suffix = self.buffer[-i:]
                        if self.CLOSE_TAG.startswith(suffix):
                            potential_prefix_len = i

                    if potential_prefix_len > 0:
                        thought_part = self.buffer[:-potential_prefix_len]
                        self.buffer = self.buffer[-potential_prefix_len:]
                        if self.capture_thoughts and thought_part:
                            thought_out.append(thought_part)
                        break
                    else:
                        if self.capture_thoughts:
                            thought_out.append(self.buffer)
                        self.buffer = ""

        return "".join(clean_out), "".join(thought_out)

    def flush(self) -> Tuple[str, str]:
        """
        Flush any remaining text in the buffer when stream ends.
        """
        clean_out = ""
        thought_out = ""
        if self.in_think_block:
            if self.capture_thoughts:
                thought_out = self.buffer
        else:
            clean_out = self.buffer
        self.buffer = ""
        return clean_out, thought_out


class SentenceChunker:
    """
    Buffers streaming tokens and yields complete sentences or natural phrases
    suitable for immediate Text-To-Speech (TTS) synthesis in live phone calls.
    Avoids long delays before speech starts.
    """

    # Sentence boundary delimiters
    # Include punctuation followed by whitespace or common conversational breaks
    SENTENCE_SPLIT_REGEX = re.compile(r'([.?!]+(?:\s+|\Z)|[\n\r]+)')

    def __init__(self, min_chunk_len: int = 15):
        self.buffer = ""
        self.min_chunk_len = min_chunk_len

    def feed(self, text: str) -> List[str]:
        """
        Feed text into the chunker and return list of completed sentences/phrases.
        """
        if not text:
            return []

        self.buffer += text
        chunks = []

        # Find sentence boundaries
        parts = self.SENTENCE_SPLIT_REGEX.split(self.buffer)
        # parts will look like: [text1, delimiter1, text2, delimiter2, ..., remaining_text]
        if len(parts) > 1:
            # We have at least one delimiter
            i = 0
            built = ""
            while i < len(parts) - 1:
                sentence_part = parts[i] + parts[i + 1]
                built += sentence_part
                # Only chunk if accumulated length exceeds min_chunk_len or contains definite end of sentence
                if len(built.strip()) >= self.min_chunk_len or any(p in built for p in ['.', '!', '?', '\n']):
                    cleaned = built.strip()
                    if cleaned:
                        chunks.append(cleaned)
                    built = ""
                i += 2

            # The last element in parts is what remains after the last delimiter
            self.buffer = built + parts[-1]

        return chunks

    def flush(self) -> Optional[str]:
        """
        Flush remaining text in buffer as final chunk.
        """
        remaining = self.buffer.strip()
        self.buffer = ""
        if remaining:
            return remaining
        return None
