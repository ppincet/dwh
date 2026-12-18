import pyodbc
SQL_TYPE_MAP = {
    "BIGINT": pyodbc.SQL_BIGINT,
    "VARCHAR": pyodbc.SQL_VARCHAR,
    "NVARCHAR": pyodbc.SQL_WVARCHAR,
    "DECIMAL": pyodbc.SQL_DECIMAL,
    "NUMERIC": pyodbc.SQL_NUMERIC,
}