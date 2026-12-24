import pyodbc
SQL_TYPE_MAP = {
    "BIGINT": pyodbc.SQL_BIGINT,
    "VARCHAR": pyodbc.SQL_VARCHAR,
    "NVARCHAR": pyodbc.SQL_WVARCHAR,
    "DECIMAL": pyodbc.SQL_DECIMAL,
    "NUMERIC": pyodbc.SQL_NUMERIC,
    "DATE": pyodbc.SQL_TYPE_DATE,
    "DATETIME2": getattr(pyodbc, "SQL_SS_TIMESTAMP2", pyodbc.SQL_TYPE_TIMESTAMP),
    "TINYINT": pyodbc.SQL_TINYINT,
    "CHAR": pyodbc.SQL_CHAR,
    "BIT": pyodbc.SQL_BIT
}