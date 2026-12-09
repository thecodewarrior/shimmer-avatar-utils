import logging
import re
from dataclasses import dataclass

import bpy
from typing import Mapping, Iterator, Iterable, TypeVar

logger = logging.getLogger('shimmer.tags')

tag_pattern = re.compile(r'\[([^]]+)]')


@dataclass
class Tag(Mapping):
    name: str
    values: list[str]

    def __getitem__(self, index: int) -> str:
        return self.values[index]

    def __len__(self) -> int:
        return len(self.values)

    def __iter__(self) -> Iterator[str]:
        return iter(self.values)

    def __str__(self) -> str:
        return f'[{":".join((self.name, *self.values))}]'

    @staticmethod
    def parse(tag_str: str) -> 'Tag':
        logger.info(f'parsing {tag_str}')
        split_tag = tag_str.split(':')
        return Tag(split_tag[0], split_tag[1:])


def parse_tags(name_or_obj: str | bpy.types.ID) -> list[Tag]:
    name = name_or_obj if isinstance(name_or_obj, str) else name_or_obj.name
    matches: list[str] = tag_pattern.findall(name)
    return [Tag.parse(match) for match in matches]

def find_tag(name_or_obj: str | bpy.types.ID, tag_name: str) -> Tag | None:
    return next((tag for tag in parse_tags(name_or_obj) if tag.name == tag_name), None)

O = TypeVar('O', bound=bpy.types.ID)

def collect_tags(objects: Iterable[O] | Iterator[O]) -> Iterator[tuple[Tag, O]]:
    return ((tag, obj) for obj in objects for tag in parse_tags(obj))