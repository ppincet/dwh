--- -- [0] session part
insert ZSESSION (
    [ID],
    [PARENTID],
    [P_START],
    [P_END],
    [COMMAND],
    [STATUS]
)
values (?, ?, ?, ?, ?, ?)

--- -- [1] log part
insert ZLOG (
    [SESSIONID],
    [COMMAND],
    [MSG],
    [LEVEL],
    [STAMP]
) values (?, ?, ?, ?, ?)
--- -- [2] metric part
insert ZMETRIC (
    [SESSIONID],
    [COMMAND],    
    [LEVEL],
    [DURATION],
    [SIZE],
    [ROWS],
    [STAMP]
) values (?, ?, ?, ?, ?, ?, ?)