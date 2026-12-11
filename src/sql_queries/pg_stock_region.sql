--- --[0] create part
drop table if exists ZLSF_REG;
create table ZLSF_REG (
    ZID bigint not null,
    ZRID bigint,
    ZREG nvarchar(100),
    primary key (ZID)
)
--- --[1] select part
select 
    key0,
    stock_id_region,
    stock_name_region
from stock_region
--- --[2] insert part
truncate table ZLSF_REG;
insert ZLSF_REG (
    ZID,
    ZRID,
    ZREG
) 
values (?, ?, ?)