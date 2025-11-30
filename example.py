from dataclasses import dataclass, field
from typing import List, Optional

@dataclass
class Proxy:
    ip: str
    change_ip: str

class Avito_Con:
    urls: List[str]
    proxy_: Optional[str]
    proxy_change_ip: Optional[str]
    key_words: List[str]
    bad_words: List[str]

