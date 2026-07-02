import re
import unicodedata

class TextNormalizer:
    @staticmethod
    def normalize(text: str) -> str:
        if not text:
            return ""
        
        # 1. Unicode normalization
        text = unicodedata.normalize("NFKC", text)

        # 2. Fix hyphenation at line breaks
        # Look for: word + hyphen + newline + lowercase letter
        # Example: "Infor-\nmation" -> "Information"
        text = re.sub(r'(\w+)-\s*\n\s*([a-z])', r'\1\2', text)
        
        # 3. Remove invisible control characters
        text = re.sub(r'[\u200b\u200e\u200f\ufeff]', '', text)
        
        # 4. Reduce multiple horizontal spaces
        text = re.sub(r'[ \t]+', ' ', text)
        
        # 5. Limit multiple line breaks (max 2)
        text = re.sub(r'\n{3,}', '\n\n', text)
        
        return text.strip()