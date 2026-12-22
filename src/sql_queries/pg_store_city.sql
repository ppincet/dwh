--- --[0] create part
drop table if exists ZLSF_CITY;
create table ZLSF_CITY (
    ZID bigint not null,
    ZREG bigint,
    ZCITY nvarchar(100),
    primary key (ZID)
)
--- --[1] select part
select 
    key0,
    stock_region_city,
    stock_name_city
from stock_city
--- --[2] insert part
insert ZLSF_CITY (
    ZID,
    ZREG,
    ZCITY
) 
values (?, ?, ?)
--- --[3] trunc part
truncate table ZLSF_CITY;