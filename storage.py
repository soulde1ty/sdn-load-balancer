"""Optional persistence for saved plans. Redis is a disposable read cache."""
import json
import os
from uuid import UUID, uuid4

import psycopg
import redis
from psycopg.types.json import Jsonb


class History:
    def __init__(self):
        self.dsn = os.getenv("DATABASE_URL")
        url = os.getenv("REDIS_URL")
        self.cache = redis.Redis.from_url(url, socket_timeout=1, socket_connect_timeout=1) if url else None

    def save(self, payload: dict) -> UUID:
        key = uuid4()
        with psycopg.connect(self.dsn, connect_timeout=3) as db:
            db.execute("""CREATE TABLE IF NOT EXISTS plans (
                       id uuid PRIMARY KEY, created_at timestamptz DEFAULT now(),
                       payload jsonb NOT NULL)""")
            db.execute("INSERT INTO plans (id, payload) VALUES (%s, %s)", (key, Jsonb(payload)))
        return key

    def read(self, key: UUID) -> dict | None:
        cache_key = f"sdn:plan:{key}"
        if self.cache:
            try:
                value = self.cache.get(cache_key)
                if value:
                    return json.loads(value)
            except (redis.RedisError, ValueError):
                pass
        try:
            with psycopg.connect(self.dsn, connect_timeout=3) as db:
                row = db.execute("SELECT payload FROM plans WHERE id = %s", (key,)).fetchone()
        except psycopg.errors.UndefinedTable:
            return None
        if not row:
            return None
        if self.cache:
            try:
                self.cache.setex(cache_key, 300, json.dumps(row[0]))
            except redis.RedisError:
                pass
        return row[0]
