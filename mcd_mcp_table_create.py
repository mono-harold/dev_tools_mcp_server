import logging
import os
import re
import uuid
from datetime import datetime

import asyncpg
from dotenv import load_dotenv

from mcd_mcp_db import mcp

load_dotenv()

# PostgreSQL connection settings
PG_HOST = os.environ.get("PG_HOST", "localhost")
PG_PORT = int(os.environ.get("PG_PORT", "5432"))
PG_DATABASE = os.environ.get("PG_DATABASE", "mcd")
PG_USER = os.environ.get("PG_USER", "postgres")
PG_PASSWORD = os.environ.get("PG_PASSWORD", "")
TENANT_CD = os.environ.get("TENANT_CD", "")
NAMING_CONVENTION = os.environ.get("NAMING_CONVENTION", "UPPER_SNAKE")
ALLOWED_COLUMN_TYPES = {
    t.strip().upper()
    for t in os.environ.get(
        "ALLOWED_COLUMN_TYPES",
        "VARCHAR,CHAR,TEXT,JSONB,SMALLINT,INT,NUMERIC,BIGINT,DATE,TIME,TIMESTAMP,TIMESTAMPTZ",
    ).split(",")
    if t.strip()
}

# Lazy-initialized connection pool
_pool: asyncpg.Pool | None = None


async def get_pool() -> asyncpg.Pool:
    """Get or create the asyncpg connection pool."""
    global _pool
    if _pool is None:
        _pool = await asyncpg.create_pool(
            host=PG_HOST,
            port=PG_PORT,
            database=PG_DATABASE,
            user=PG_USER,
            password=PG_PASSWORD,
            min_size=1,
            max_size=5,
        )
    return _pool


def _now() -> tuple[str, str]:
    """Return (date_str, time_str) for audit columns."""
    now = datetime.now()
    return now.strftime("%Y%m%d"), now.strftime("%H%M%S") + f"{now.microsecond // 1000:03d}"


def _to_physical_name(name: str) -> str:
    """Apply the configured naming convention to a physical name.

    Converts camelCase, PascalCase, or space/hyphen-separated words
    to the target convention (UPPER_SNAKE, lower_snake, or none).
    """
    if NAMING_CONVENTION == "none":
        return name
    # Split on camelCase boundaries, hyphens, spaces, and existing underscores
    words = re.sub(r'([a-z0-9])([A-Z])', r'\1_\2', name)
    words = re.sub(r'([A-Z]+)([A-Z][a-z])', r'\1_\2', words)
    words = re.sub(r'[\s\-]+', '_', words)
    if NAMING_CONVENTION == "UPPER_SNAKE":
        return words.upper()
    if NAMING_CONVENTION == "lower_snake":
        return words.lower()
    return name


def _validate_physical_name(name: str) -> str | None:
    """Validate that a physical name is alphanumeric (with underscores) and does not start with a digit.
    Returns an error message if invalid, None if valid.
    """
    if not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*', name):
        if name and name[0].isdigit():
            return f"Physical name '{name}' must not start with a number."
        return f"Physical name '{name}' must contain only alphanumeric characters and underscores."
    return None


@mcp.tool()
async def validate_user(userId: str, branchName: str) -> str:
    """Validate a user exists in the workspace and return their metakeeperId.

    Args:
        userId: The user ID to validate
        branchName: The branch name the user is working on
    """
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            row = await conn.fetchrow(
                """
                SELECT metakeeperid FROM scdpworkspace
                WHERE userid = $1 AND branchname = $2
                  AND tenantcode = $3 AND sys_tenantcode = $3
                  AND deleteflag = 0
                """,
                userId, branchName, TENANT_CD,
            )
        if row:
            return f"OK: metakeeperId={row['metakeeperid']}"
        return f"ERROR: No workspace found for userId={userId}, branchName={branchName}"
    except asyncpg.PostgresError as e:
        logging.error("validate_user failed", exc_info=True)
        return f"ERROR: Database error — {e}"
    except Exception as e:
        logging.error("validate_user failed", exc_info=True)
        return f"ERROR: {e}"


@mcp.tool()
async def create_table(userId: str, metakeeperId: str, tableName: str, tableLogicalName: str, categoryName: str) -> str:
    """Create a new database table definition.

    Args:
        userId: The user ID (from validate_user) — used for createdby/updatedby audit fields
        metakeeperId: The metakeeper ID from validate_user
        tableName: Physical table name (e.g. my_table)
        tableLogicalName: Logical/display name for the table
        categoryName: Category to group the table under
    """
    try:
        tableName = _to_physical_name(tableName)
        if err := _validate_physical_name(tableName):
            return f"ERROR: {err}"
        pool = await get_pool()
        async with pool.acquire() as conn:
            # Check uniqueness
            dup = await conn.fetchrow(
                """
                SELECT tableid FROM scdpdbtabledefinition
                WHERE sys_tenantcode = $1
                  AND (dbtablename = $2 OR dbtablelogicalname = $3)
                  AND deleteflag = 0
                """,
                TENANT_CD, tableName, tableLogicalName,
            )
            if dup:
                return f"ERROR: Table already exists with tableId={dup['tableid']} (matching name or logical name)"

            table_id = str(uuid.uuid4())
            date_str, time_str = _now()

            await conn.execute(
                """
                INSERT INTO scdpdbtabledefinition
                  (cid, metakeeperid, tableid, categoryname, dbtablename, dbtablelogicalname,
                   note, snapshotid, lockflag, lockuserid, defaulttableflag,
                   generatedefaultcolumnsflag, generatedbaccessorflag, additionalinformation,
                   donotdeployflag, programname, createdate, createtime, createdby,
                   updatedate, updatetime, updatedby, updatecount, deleteflag, sys_tenantcode)
                VALUES ('DbTableDefinition', $1, $2, $3, $4, $5,
                   '', '', 0, '', 0, 1, 0, '{}'::jsonb, 0,
                   'mcd_mcp_table_create', $6, $7, $8, $6, $7, $8, 0, 0, $9)
                """,
                metakeeperId, table_id, categoryName, tableName, tableLogicalName,
                date_str, time_str, userId,
                TENANT_CD,
            )
        return f"OK: tableId={table_id}"
    except asyncpg.PostgresError as e:
        logging.error("create_table failed", exc_info=True)
        return f"ERROR: Database error — {e}"
    except Exception as e:
        logging.error("create_table failed", exc_info=True)
        return f"ERROR: {e}"


@mcp.tool()
async def translate_column_name(logicalName: str) -> str:
    """Look up the physical column name for a logical name in the term dictionary.

    Args:
        logicalName: The Japanese/logical column name to translate
    """
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            row = await conn.fetchrow(
                """
                SELECT physicalkeyword FROM scdptermdictionary
                WHERE keyword = $1 AND tenantcode = $2 AND sys_tenantcode = $2
                  AND deleteflag = 0
                """,
                logicalName, TENANT_CD,
            )
        if row:
            return f"OK: physicalName={row['physicalkeyword']}"
        return "NOT_FOUND"
    except asyncpg.PostgresError as e:
        logging.error("translate_column_name failed", exc_info=True)
        return f"ERROR: Database error — {e}"
    except Exception as e:
        logging.error("translate_column_name failed", exc_info=True)
        return f"ERROR: {e}"


@mcp.tool()
async def save_term_translation(userId: str, keyword: str, physicalkeyword: str) -> str:
    """Save a new term translation (logical name → physical name) to the dictionary.

    Args:
        userId: The user ID (from validate_user) — used for createdby/updatedby audit fields
        keyword: The logical/Japanese keyword
        physicalkeyword: The physical/English translation
    """
    try:
        physicalkeyword = _to_physical_name(physicalkeyword)
        if err := _validate_physical_name(physicalkeyword):
            return f"ERROR: {err}"
        pool = await get_pool()
        async with pool.acquire() as conn:
            existing = await conn.fetchrow(
                """
                SELECT keyword FROM scdptermdictionary
                WHERE keyword = $1 AND tenantcode = $2 AND sys_tenantcode = $2
                  AND deleteflag = 0
                """,
                keyword, TENANT_CD,
            )
            if existing:
                return f"ERROR: Term '{keyword}' already exists in the dictionary"

            cid = str(uuid.uuid4())
            date_str, time_str = _now()

            await conn.execute(
                """
                INSERT INTO scdptermdictionary
                  (cid, tenantcode, keyword, physicalkeyword, note, programname,
                   createdate, createtime, createdby, updatedate, updatetime, updatedby,
                   updatecount, deleteflag, sys_tenantcode)
                VALUES ($1, $2, $3, $4, '', 'mcd_mcp_table_create',
                   $5, $6, $7, $5, $6, $7, 0, 0, $2)
                """,
                cid, TENANT_CD, keyword, physicalkeyword,
                date_str, time_str, userId,
            )
        return f"OK: Saved translation '{keyword}' → '{physicalkeyword}'"
    except asyncpg.PostgresError as e:
        logging.error("save_term_translation failed", exc_info=True)
        return f"ERROR: Database error — {e}"
    except Exception as e:
        logging.error("save_term_translation failed", exc_info=True)
        return f"ERROR: {e}"


@mcp.tool()
async def add_column(
    userId: str,
    tableId: str,
    columnLogicalName: str,
    columnName: str,
    columnType: str = "",
    columnLength: str = "",
    nullableFlag: int = 0,
    sortKey: int = 0,
    stereotype: str = "",
) -> str:
    """Add a column definition to an existing table.

    Args:
        userId: The user ID (from validate_user) — used for createdby/updatedby audit fields
        tableId: The table ID returned by create_table
        columnLogicalName: Logical/display name for the column
        columnName: Physical column name
        columnType: DB column type. Allowed values configured via ALLOWED_COLUMN_TYPES env var. Defaults to empty.
        columnLength: Column length (e.g. 256). Defaults to empty.
        nullableFlag: 1 if nullable, 0 if not. Defaults to 0.
        sortKey: Sort order key. Defaults to 0.
        stereotype: Column stereotype. Use 'pk' for primary key columns. Defaults to empty.
    """
    try:
        if columnType and columnType.upper() not in ALLOWED_COLUMN_TYPES:
            allowed = ", ".join(sorted(ALLOWED_COLUMN_TYPES))
            return f"ERROR: Invalid columnType '{columnType}'. Allowed types: {allowed}"
        columnType = columnType.upper() if columnType else columnType
        columnName = _to_physical_name(columnName)
        if err := _validate_physical_name(columnName):
            return f"ERROR: {err}"
        pool = await get_pool()
        async with pool.acquire() as conn:
            # Verify table exists and get metakeeperid
            table_row = await conn.fetchrow(
                """
                SELECT metakeeperid FROM scdpdbtabledefinition
                WHERE tableid = $1 AND sys_tenantcode = $2 AND deleteflag = 0
                """,
                tableId, TENANT_CD,
            )
            if not table_row:
                return f"ERROR: Table with tableId={tableId} not found"

            metakeeper_id = table_row["metakeeperid"]

            # Check duplicate column
            dup = await conn.fetchrow(
                """
                SELECT columnid FROM scdpdbtablecolumndefinition
                WHERE tableid = $1 AND (dbcolumnname = $2 OR dbcolumnlogicalname = $3)
                  AND metakeeperid = $4 AND sys_tenantcode = $5 AND deleteflag = 0
                """,
                tableId, columnName, columnLogicalName, metakeeper_id, TENANT_CD,
            )
            if dup:
                return f"ERROR: Column already exists with columnId={dup['columnid']}"

            column_id = str(uuid.uuid4())
            date_str, time_str = _now()

            await conn.execute(
                """
                INSERT INTO scdpdbtablecolumndefinition
                  (cid, metakeeperid, columnid, tableid,
                   dbcolumnlogicalname, dbcolumnname, dbcolumntype, dbcolumnlength,
                   defaultvalue, nullableflag, sortkey,
                   stereotype, typepatternname, snapshotid, additionalinformation,
                   excludedoptimisticlock,
                   programname, createdate, createtime, createdby,
                   updatedate, updatetime, updatedby, updatecount, deleteflag, sys_tenantcode)
                VALUES ('DbTableColumnDefinition', $1, $2, $3,
                   $4, $5, $6, $7,
                   '', $8, $9,
                   $10, '', '', '{}'::jsonb,
                   0,
                   'mcd_mcp_table_create', $11, $12, $13,
                   $11, $12, $13, 0, 0, $14)
                """,
                metakeeper_id, column_id, tableId,
                columnLogicalName, columnName, columnType, columnLength,
                nullableFlag, sortKey,
                stereotype,
                date_str, time_str, userId,
                TENANT_CD,
            )
        return f"OK: columnId={column_id}"
    except asyncpg.PostgresError as e:
        logging.error("add_column failed", exc_info=True)
        return f"ERROR: Database error — {e}"
    except Exception as e:
        logging.error("add_column failed", exc_info=True)
        return f"ERROR: {e}"


@mcp.tool()
async def get_table_info(userId: str, tableName: str) -> str:
    """Look up a table definition by physical or logical name.
    Searches both working (uncommitted) data via scdpworkspace and
    committed data via scdpmetabranch, returning the tableId, branch,
    and data source for each match.

    Args:
        userId: The user ID — used to find working (uncommitted) data in the user's workspace
        tableName: The physical table name (dbtablename) or logical name (dbtablelogicalname) to search for
    """
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            rows = await conn.fetch(
                """
                SELECT td.tableid, td.dbtablename, td.dbtablelogicalname,
                       td.categoryname, td.note,
                       w.branchname, 'working' AS datasource
                FROM scdpdbtabledefinition td
                INNER JOIN scdpworkspace w
                    ON w.metakeeperid = td.metakeeperid
                   AND w.sys_tenantcode = td.sys_tenantcode
                   AND w.userid = $1
                WHERE (td.dbtablename = $2 OR td.dbtablelogicalname = $2)
                  AND td.sys_tenantcode = $3
                  AND td.deleteflag = 0
                UNION
                SELECT td.tableid, td.dbtablename, td.dbtablelogicalname,
                       td.categoryname, td.note,
                       b.branchname, 'committed' AS datasource
                FROM scdpdbtabledefinition td
                INNER JOIN scdpmetabranch b
                    ON b.metakeeperid = td.metakeeperid
                   AND b.sys_tenantcode = td.sys_tenantcode
                WHERE (td.dbtablename = $2 OR td.dbtablelogicalname = $2)
                  AND td.sys_tenantcode = $3
                  AND td.deleteflag = 0
                """,
                userId, tableName, TENANT_CD,
            )
        if not rows:
            return f"ERROR: No table found matching '{tableName}' for userId={userId}"

        results = []
        for r in rows:
            source_label = "working (not committed)" if r["datasource"] == "working" else "committed"
            results.append(
                f"tableId: {r['tableid']}\n"
                f"  dbtablename: {r['dbtablename']}\n"
                f"  dbtablelogicalname: {r['dbtablelogicalname']}\n"
                f"  categoryname: {r['categoryname']}\n"
                f"  note: {r['note']}\n"
                f"  branchname: {r['branchname']}\n"
                f"  datasource: {source_label}"
            )
        return f"OK: Found {len(rows)} match(es)\n\n" + "\n---\n".join(results)
    except asyncpg.PostgresError as e:
        logging.error("get_table_info failed", exc_info=True)
        return f"ERROR: Database error — {e}"
    except Exception as e:
        logging.error("get_table_info failed", exc_info=True)
        return f"ERROR: {e}"


@mcp.tool()
async def get_column_info(tableId: str) -> str:
    """List all columns for a given table. Use this when the columnId is not known so the
    user can identify which column to update. If the tableId is not known either, first call
    get_table_info to look it up by table name, then call this tool with the returned tableId.

    Args:
        tableId: The table ID (from create_table or get_table_info)
    """
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            # Verify table exists
            table_row = await conn.fetchrow(
                """
                SELECT dbtablename, dbtablelogicalname FROM scdpdbtabledefinition
                WHERE tableid = $1 AND sys_tenantcode = $2 AND deleteflag = 0
                """,
                tableId, TENANT_CD,
            )
            if not table_row:
                return f"ERROR: Table with tableId={tableId} not found"

            rows = await conn.fetch(
                """
                SELECT columnid, dbcolumnlogicalname, dbcolumnname, dbcolumntype,
                       dbcolumnlength, nullableflag, sortkey, stereotype
                FROM scdpdbtablecolumndefinition
                WHERE tableid = $1 AND sys_tenantcode = $2 AND deleteflag = 0
                ORDER BY sortkey, dbcolumnname
                """,
                tableId, TENANT_CD,
            )
        if not rows:
            return (
                f"OK: Table '{table_row['dbtablename']}' ({table_row['dbtablelogicalname']}) "
                "has no columns yet"
            )

        results = []
        for r in rows:
            results.append(
                f"columnId: {r['columnid']}\n"
                f"  logicalName: {r['dbcolumnlogicalname']}\n"
                f"  physicalName: {r['dbcolumnname']}\n"
                f"  type: {r['dbcolumntype']}  length: {r['dbcolumnlength']}\n"
                f"  nullable: {r['nullableflag']}  sortKey: {r['sortkey']}  stereotype: {r['stereotype']}"
            )
        header = (
            f"OK: Table '{table_row['dbtablename']}' ({table_row['dbtablelogicalname']}) "
            f"— {len(rows)} column(s)\n\n"
        )
        return header + "\n---\n".join(results)
    except asyncpg.PostgresError as e:
        logging.error("get_column_info failed", exc_info=True)
        return f"ERROR: Database error — {e}"
    except Exception as e:
        logging.error("get_column_info failed", exc_info=True)
        return f"ERROR: {e}"


@mcp.tool()
async def update_column(
    userId: str,
    tableId: str,
    columnId: str,
    columnLogicalName: str | None = None,
    columnName: str | None = None,
    columnType: str | None = None,
    columnLength: str | None = None,
    nullableFlag: int | None = None,
    sortKey: int | None = None,
    stereotype: str | None = None,
) -> str:
    """Update an existing column definition. Only the fields provided (non-null) will be updated.
    The updatedate, updatetime, updatedby, and updatecount are set automatically.

    If the tableId is not known, first call get_table_info to look it up by table name.
    If the columnId is not known, ask the user for the column logical or physical name,
    then call get_column_info to list the columns and find the columnId.

    Args:
        userId: The user ID (from validate_user) — used for updatedby audit field
        tableId: The table ID that owns this column
        columnId: The column ID to update (from get_column_info or add_column)
        columnLogicalName: New logical name. Pass null/omit to keep current value.
        columnName: New physical column name. Pass null/omit to keep current value.
        columnType: New column type. Pass null/omit to keep current value.
        columnLength: New column length. Pass null/omit to keep current value.
        nullableFlag: New nullable flag (0 or 1). Pass null/omit to keep current value.
        sortKey: New sort key. Pass null/omit to keep current value.
        stereotype: New stereotype (e.g. 'pk'). Pass null/omit to keep current value.
    """
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            # Verify column exists
            existing = await conn.fetchrow(
                """
                SELECT columnid FROM scdpdbtablecolumndefinition
                WHERE tableid = $1 AND columnid = $2 AND sys_tenantcode = $3 AND deleteflag = 0
                """,
                tableId, columnId, TENANT_CD,
            )
            if not existing:
                return f"ERROR: Column with columnId={columnId} not found in tableId={tableId}"

            # Build dynamic SET clause from provided fields
            set_clauses: list[str] = []
            params: list[object] = []
            idx = 1

            if columnLogicalName is not None:
                set_clauses.append(f"dbcolumnlogicalname = ${idx}")
                params.append(columnLogicalName)
                idx += 1
            if columnName is not None:
                columnName = _to_physical_name(columnName)
                if err := _validate_physical_name(columnName):
                    return f"ERROR: {err}"
                set_clauses.append(f"dbcolumnname = ${idx}")
                params.append(columnName)
                idx += 1
            if columnType is not None:
                if columnType and columnType.upper() not in ALLOWED_COLUMN_TYPES:
                    allowed = ", ".join(sorted(ALLOWED_COLUMN_TYPES))
                    return f"ERROR: Invalid columnType '{columnType}'. Allowed types: {allowed}"
                set_clauses.append(f"dbcolumntype = ${idx}")
                params.append(columnType.upper() if columnType else columnType)
                idx += 1
            if columnLength is not None:
                set_clauses.append(f"dbcolumnlength = ${idx}")
                params.append(columnLength)
                idx += 1
            if nullableFlag is not None:
                set_clauses.append(f"nullableflag = ${idx}")
                params.append(nullableFlag)
                idx += 1
            if sortKey is not None:
                set_clauses.append(f"sortkey = ${idx}")
                params.append(sortKey)
                idx += 1
            if stereotype is not None:
                set_clauses.append(f"stereotype = ${idx}")
                params.append(stereotype)
                idx += 1

            if not set_clauses:
                return "ERROR: No fields provided to update"

            # Audit columns
            date_str, time_str = _now()
            set_clauses.append(f"updatedate = ${idx}")
            params.append(date_str)
            idx += 1
            set_clauses.append(f"updatetime = ${idx}")
            params.append(time_str)
            idx += 1
            set_clauses.append(f"updatedby = ${idx}")
            params.append(userId)
            idx += 1
            set_clauses.append(f"updatecount = updatecount + 1")

            # WHERE params
            params.append(tableId)
            tid_idx = idx
            idx += 1
            params.append(columnId)
            cid_idx = idx
            idx += 1
            params.append(TENANT_CD)
            tc_idx = idx

            query = (
                f"UPDATE scdpdbtablecolumndefinition SET {', '.join(set_clauses)} "
                f"WHERE tableid = ${tid_idx} AND columnid = ${cid_idx} "
                f"AND sys_tenantcode = ${tc_idx} AND deleteflag = 0"
            )
            result = await conn.execute(query, *params)
            row_count = int(result.split()[-1])

        if row_count == 0:
            return "ERROR: Update matched no rows"
        return f"OK: Updated columnId={columnId} ({row_count} row(s) affected)"
    except asyncpg.PostgresError as e:
        logging.error("update_column failed", exc_info=True)
        return f"ERROR: Database error — {e}"
    except Exception as e:
        logging.error("update_column failed", exc_info=True)
        return f"ERROR: {e}"


@mcp.tool()
async def finalize_table(tableId: str) -> str:
    """Finalize table creation by verifying that at least one primary key column exists.
    Must be called after all columns have been added and before considering the table complete.

    Args:
        tableId: The table ID to finalize (from create_table)
    """
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            # Verify table exists
            table_row = await conn.fetchrow(
                """
                SELECT dbtablename FROM scdpdbtabledefinition
                WHERE tableid = $1 AND sys_tenantcode = $2 AND deleteflag = 0
                """,
                tableId, TENANT_CD,
            )
            if not table_row:
                return f"ERROR: Table with tableId={tableId} not found"

            # Check for PK columns
            pk_rows = await conn.fetch(
                """
                SELECT dbcolumnname, dbcolumnlogicalname FROM scdpdbtablecolumndefinition
                WHERE tableid = $1 AND sys_tenantcode = $2 AND stereotype = 'pk' AND deleteflag = 0
                """,
                tableId, TENANT_CD,
            )
            if not pk_rows:
                return (
                    f"ERROR: Table '{table_row['dbtablename']}' has no primary key columns. "
                    "Add at least one column with stereotype='pk' before finalizing."
                )

            pk_names = [f"{r['dbcolumnlogicalname']} ({r['dbcolumnname']})" for r in pk_rows]
            # Count total columns
            total = await conn.fetchval(
                """
                SELECT count(*) FROM scdpdbtablecolumndefinition
                WHERE tableid = $1 AND sys_tenantcode = $2 AND deleteflag = 0
                """,
                tableId, TENANT_CD,
            )
        return (
            f"OK: Table '{table_row['dbtablename']}' finalized with {total} column(s). "
            f"PK columns: {', '.join(pk_names)}"
        )
    except asyncpg.PostgresError as e:
        logging.error("finalize_table failed", exc_info=True)
        return f"ERROR: Database error — {e}"
    except Exception as e:
        logging.error("finalize_table failed", exc_info=True)
        return f"ERROR: {e}"


@mcp.tool()
async def preview_cancel_table(tableId: str) -> str:
    """Preview table deletion details. Call this BEFORE cancel_table_creation to show the
    user what will be deleted. Claude MUST present the returned information to the user
    and get explicit confirmation before proceeding with cancel_table_creation.

    Args:
        tableId: The table ID to preview (from create_table or get_table_info)
    """
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            table_row = await conn.fetchrow(
                """
                SELECT td.dbtablename, td.dbtablelogicalname, td.categoryname,
                       w.branchname
                FROM scdpdbtabledefinition td
                LEFT JOIN scdpworkspace w
                    ON w.metakeeperid = td.metakeeperid
                   AND w.sys_tenantcode = td.sys_tenantcode
                WHERE td.tableid = $1 AND td.sys_tenantcode = $2 AND td.deleteflag = 0
                """,
                tableId, TENANT_CD,
            )
            if not table_row:
                return f"ERROR: Table with tableId={tableId} not found"

            col_count = await conn.fetchval(
                """
                SELECT count(*) FROM scdpdbtablecolumndefinition
                WHERE tableid = $1 AND sys_tenantcode = $2 AND deleteflag = 0
                """,
                tableId, TENANT_CD,
            )
        return (
            f"CONFIRM DELETION — Show this to the user before calling cancel_table_creation:\n"
            f"  Physical name: {table_row['dbtablename']}\n"
            f"  Logical name: {table_row['dbtablelogicalname']}\n"
            f"  Category: {table_row['categoryname']}\n"
            f"  Branch: {table_row['branchname'] or 'N/A'}\n"
            f"  Columns to delete: {col_count}\n"
            f"  tableId: {tableId}"
        )
    except asyncpg.PostgresError as e:
        logging.error("preview_cancel_table failed", exc_info=True)
        return f"ERROR: Database error — {e}"
    except Exception as e:
        logging.error("preview_cancel_table failed", exc_info=True)
        return f"ERROR: {e}"


@mcp.tool()
async def cancel_table_creation(tableId: str) -> str:
    """Delete a table and all its columns. IMPORTANT: Always call preview_cancel_table first
    and confirm with the user before calling this tool.

    Args:
        tableId: The table ID to delete (from create_table or get_table_info)
    """
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            async with conn.transaction():
                col_result = await conn.execute(
                    "DELETE FROM scdpdbtablecolumndefinition WHERE tableid = $1 AND sys_tenantcode = $2",
                    tableId, TENANT_CD,
                )
                tbl_result = await conn.execute(
                    "DELETE FROM scdpdbtabledefinition WHERE tableid = $1 AND sys_tenantcode = $2",
                    tableId, TENANT_CD,
                )
            col_count = int(col_result.split()[-1])
            tbl_count = int(tbl_result.split()[-1])
        return f"OK: Deleted {tbl_count} table(s) and {col_count} column(s)"
    except asyncpg.PostgresError as e:
        logging.error("cancel_table_creation failed", exc_info=True)
        return f"ERROR: Database error — {e}"
    except Exception as e:
        logging.error("cancel_table_creation failed", exc_info=True)
        return f"ERROR: {e}"
