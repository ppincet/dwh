--- --[0] create part
drop table if exists ZLSF_ITEM;
create table ZLSF_ITEM(
    ZID bigint primary key,
    ZUOM bigint,
    ZGROUP bigint not null,
    ZBARCODE varchar(15),
    ZNETW decimal(12, 6),
    ZGROSSW decimal(12, 6),
    ZVOL decimal(10, 4),
    ZITEM varchar(250)
)
--- --[1] select part
select 
	ii.key0,
	item_itemgroup_item,
	item_uom_item,
	ss.barcode_idbarcode_sku,
	item_netweight_item,
	item_grossweight_item,
	item_volume_item,
	item_nameattribute_item
from item_item ii
join stock_sku ss
on ii.key0 = ss.key0
--- --[2] insert part
insert ZLSF_ITEM (
    ZID bigint primary key,
    ZUOM,
    ZGROUP,
    ZBARCODE,
    ZNETW,
    ZGROSSW,
    ZVOL,
    ZITEM
) values (?, ?, ?, ?, ?, ?, ?, ?)