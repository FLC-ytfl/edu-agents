# Database Guidelines

> Database patterns and conventions for this project.

---

## Overview

<!--
Document your project's database conventions here.

Questions to answer:
- What ORM/query library do you use?
- How are migrations managed?
- What are the naming conventions for tables/columns?
- How do you handle transactions?
-->

(To be filled by the team)

---

## Query Patterns

<!-- How should queries be written? Batch operations? -->

(To be filled by the team)

---

## Migrations

<!-- How to create and run migrations -->

(To be filled by the team)

---

## Naming Conventions

<!-- Table names, column names, index names -->

(To be filled by the team)

---

## Common Mistakes

<!-- Database-related mistakes your team has made -->

(To be filled by the team)

<spec-entry category="debug" keywords="sqlite,connection,windows,file-lock,context-manager" date="2026-06-04" source="edu_agents/knowledge_base.py:542">
## SQLite Connections Must Be Closed Explicitly

### 1. Scope / Trigger
- Trigger: Any backend code that writes or reads a SQLite database file, especially generated indexes under ignored output directories.

### 2. Signatures
- Use `connection = sqlite3.connect(path)`.
- Close with `finally: connection.close()`.

### 3. Contracts
- The database file must be releasable immediately after index build or search.
- Do not rely on `with sqlite3.connect(path) as connection:` to close the file handle.

### 4. Validation & Error Matrix
- Temporary directory cleanup fails on Windows -> check for an unclosed SQLite connection.
- Rebuilding `index.sqlite` fails with file lock -> close all connections explicitly.

### 5. Good/Base/Bad Cases
- Good: `try: ... connection.commit() finally: connection.close()`.
- Base: In-memory SQLite checks should also close the connection.
- Bad: Assuming the SQLite context manager closes the connection.

### 6. Tests Required
- Build a SQLite index in a temporary directory, query it, then let the temporary directory clean up on Windows.
- Assert search results before cleanup so both write and read paths are covered.

### 7. Wrong vs Correct
#### Wrong
```python
with sqlite3.connect(index_path) as connection:
    connection.execute("CREATE TABLE segments (...)")
```

#### Correct
```python
connection = sqlite3.connect(index_path)
try:
    connection.execute("CREATE TABLE segments (...)")
    connection.commit()
finally:
    connection.close()
```
</spec-entry>
