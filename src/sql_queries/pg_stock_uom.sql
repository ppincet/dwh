--- --[0] create part
drop table if exists ZLSF_UOM;
create table ZLSF_UOM (
    ZID bigint,
    ZNAME nvarchar(50),
    ZSNAME nvarchar(100),
    primary key (ZID)
)

--- --[1] select part
select 
    key0,
    stock_name_uom,
    stock_shortname_uom
from stock_uom
--- --[2] insert part
insert ZLSF_UOM (
    ZID,
    ZNAME,
    ZSNAME
) values (?, ?, ?)
--- --[3] trunc part
truncate table ZLSF_UOM