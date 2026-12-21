--- --[0] create part
drop table if exists ZLSF_ITEM_GROUP;
create table ZLSF_ITEM_GROUP(
    ZID bigint primary key,
    ZPARENT bigint,
    ZCODE varchar(100),
    ZCMAN bigint,
    ZASNT bigint,
    ZBOSS bigint,
    ZGROUP nvarchar(250)
)
--- --[1] select part
select 
	key0,
	item_parent_itemgroup,
	item_id_itemgroup,
	coalesce(item_dataitemmanager_itemgroup, 0),
	coalesce(item_dataitemassistant_itemgroup, 0),
	coalesce(item_dataitembossdepartment_itemgroup, 0),
	item_name_itemgroup
from item_itemgroup
--- --[2] insert part
insert ZLSF_ITEM_GROUP (
    ZID,
    ZPARENT,
    ZCODE,
    ZCMAN,
    ZASNT,
    ZBOSS,
    ZGROUP
) values (?, ?, ?, ?, ?, ?, ?)
--- --[3] trunc part
truncate table ZLSF_ITEM_GROUP
