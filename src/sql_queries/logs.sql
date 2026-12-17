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
--- -- [2] metric part