from alembic import op

revision = "001"
down_revision = None


def upgrade():
    op.execute("""
        CREATE TABLE streams (
            topic text PRIMARY KEY,
            zone_id bigint CHECK (zone_id > 0),
            kind text NOT NULL,
            device text NOT NULL,
            sensor text NOT NULL,
            source text NOT NULL,
            profile integer,
            UNIQUE (device, sensor, kind)
        )
    """)
    op.execute("""
        CREATE TABLE calibration (
            sensor text NOT NULL, version integer NOT NULL CHECK(version > 0),
            dry integer NOT NULL CHECK(dry BETWEEN 0 AND 4095),
            wet integer NOT NULL CHECK(wet BETWEEN 0 AND 4095 AND wet <> dry),
            PRIMARY KEY(sensor, version)
        )
    """)
    op.execute("""
        CREATE TABLE readings (
            id bigserial PRIMARY KEY,
            topic text NOT NULL REFERENCES streams(topic),
            received_at timestamptz NOT NULL,
            message_id text,
            data jsonb NOT NULL,
            UNIQUE(topic, message_id)
        )
    """)
    op.execute("CREATE INDEX latest_idx ON readings(topic, id DESC)")
    op.execute("CREATE INDEX history_idx ON readings(received_at DESC, id DESC)")
    op.execute(
        "CREATE INDEX stream_history_idx ON readings(topic, received_at DESC, id DESC)"
    )


def downgrade():
    for name in ("readings", "streams", "calibration"):
        op.drop_table(name)
