--- --[0] create part
drop table if exists ZLSF_STAFF;
create table ZLSF_STAFF (
    ZID bigint not null primary key,
    ZLAST_NAME nvarchar(100),
    ZFIRST_NAME nvarchar(100)
)
--- --[1] select part
with staff as(
select 
	key0,
	authentication_lastname_contact,
	authentication_firstname_contact
from  authentication_contact ac
where exists (
	select 1 from item_itemgroup ig
	where ig.item_dataitemmanager_itemgroup = ac.key0
		or ig.item_dataitemassistant_itemgroup = ac.key0
		or ig.item_dataitembossdepartment_itemgroup = ac.key0
)
union all
select 
	key0,
	authentication_lastname_contact,
	authentication_firstname_contact
from  authentication_contact ac
where exists (
	select 1 from store_departmentstore ds
	join store_store ss on ss.key0 = ds.store_store_departmentstore
	where ss.store_manager_store = ac.key0
		or ss.store_chairman_store = ac.key0
)) 
select distinct * from staff
--- --[2] insert part
insert ZLSF_STAFF (
    ZID,
    ZLAST_NAME,
    ZFIRST_NAME
) values (?, ?, ?) 
--- --[3]trunc part
truncate table ZLSF_STAFF
