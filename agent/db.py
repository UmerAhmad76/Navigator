import os

import psycopg
from psycopg.rows import dict_row


def db():
    return psycopg.connect(
        os.environ["DATABASE_URL"], row_factory=dict_row, connect_timeout=4
    )


def init():
    with db() as c:
        c.execute(open("migrations/001.sql").read())


def log(c, rid, label, frame=None):
    c.execute(
        "insert into events(run_id,label,frame) values(%s,%s,%s)", (rid, label, frame)
    )


if __name__ == "__main__":
    init()
