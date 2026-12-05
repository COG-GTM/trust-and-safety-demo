import gc
import weakref
from typing import Iterator

import pytest
from osprey.engine.ast.sources import Sources
from osprey.engine.udf.registry import UDFRegistry
from osprey.worker.lib.osprey_engine import OspreyEngine
from osprey.worker.lib.sources_provider import StaticSourcesProvider


class _SwappableSourcesProvider(StaticSourcesProvider):
    def swap(self, sources: Sources) -> None:
        self._sources = sources


@pytest.fixture(autouse=True)
def _unfreeze_after_test() -> Iterator[None]:
    yield
    gc.unfreeze()


def test_engine_freezes_compiled_graph_out_of_gc_scans() -> None:
    gc.unfreeze()
    engine = OspreyEngine(StaticSourcesProvider(Sources.from_dict({'main.sml': 'A = 1'})), UDFRegistry())

    assert gc.get_freeze_count() > 0
    tracked_ids = {id(o) for o in gc.get_objects()}
    assert id(engine.execution_graph.validated_sources) not in tracked_ids


def test_replaced_graph_is_collected_after_sources_update() -> None:
    provider = _SwappableSourcesProvider(Sources.from_dict({'main.sml': 'A = 1'}))
    engine = OspreyEngine(provider, UDFRegistry())
    old_sources = weakref.ref(engine.execution_graph.validated_sources.sources)

    provider.swap(Sources.from_dict({'main.sml': 'B = 2'}))
    engine._handle_updated_sources()

    assert old_sources() is None
    tracked_ids = {id(o) for o in gc.get_objects()}
    assert id(engine.execution_graph.validated_sources) not in tracked_ids
    assert engine.execution_graph.validated_sources.sources.hash() == provider.get_current_sources().hash()
