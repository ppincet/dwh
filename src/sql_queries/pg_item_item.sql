--- --[0] create part
drop table if exists ZLSF_ITEM;
create table ZLSF_ITEM(
    ZID bigint primary key,
    ZUOM bigint,
    ZGROUP bigint,
    ZBARCODE varchar(15),
    ZNETW decimal(12, 6),
    ZGROSSW decimal(12, 6),
    ZVOL decimal(10, 4),
    ZITEM nvarchar(255)
)
--- --[1] select part
select 
	ii.key0,
	item_uom_item,
    item_itemgroup_item,
	coalesce(ss.barcode_idbarcode_sku, ''),
	cast(item_netweight_item as decimal(12,6)),
	cast(item_grossweight_item as decimal(12,6)),
	cast(coalesce(item_volume_item, 0) as decimal(10, 4)),
	item_nameattribute_item
from item_item ii
join stock_sku ss
on ii.key0 = ss.key0
--- --[2] insert part
insert ZLSF_ITEM (
    ZID,
    ZUOM,
    ZGROUP,
    ZBARCODE,
    ZNETW,
    ZGROSSW,
    ZVOL,
    ZITEM
) values (?, ?, ?, ?, ?, ?, ?, ?)
--- --[3] trunc part
truncate table ZLSF_ITEM
