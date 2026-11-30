from pyspark import Row

from jobs import mongo_writer


class _FakeCollection:
    def __init__(self):
        self.calls = []

    def bulk_write(self, operations, ordered):
        self.calls.append((list(operations), ordered))


class _FakeClient:
    collection = _FakeCollection()

    def __init__(self, *args, **kwargs):
        pass

    def __getitem__(self, _):
        return {"tickets": self.collection}

    def close(self):
        pass


def test_upsert_by_ticket_id_and_chunking(monkeypatch):
    _FakeClient.collection = _FakeCollection()
    monkeypatch.setenv("MONGO_URI", "mongodb://fake")
    monkeypatch.setattr(mongo_writer, "MongoClient", _FakeClient)
    monkeypatch.setattr(mongo_writer, "CHUNK_SIZE", 2)

    rows = [Row(ticket_id=f"t{i}", message="m") for i in range(5)]
    mongo_writer.save_tickets(iter(rows))

    calls = _FakeClient.collection.calls
    assert [len(ops) for ops, _ in calls] == [2, 2, 1]
    assert all(ordered is False for _, ordered in calls)
    first = calls[0][0][0]
    assert first._filter == {"ticket_id": "t0"} and first._upsert is True


def test_empty_partition_writes_nothing(monkeypatch):
    _FakeClient.collection = _FakeCollection()
    monkeypatch.setenv("MONGO_URI", "mongodb://fake")
    monkeypatch.setattr(mongo_writer, "MongoClient", _FakeClient)
    mongo_writer.save_tickets(iter([]))
    assert _FakeClient.collection.calls == []