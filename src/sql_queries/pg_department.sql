--- --[0] create part
drop table if exists ZLSF_DPT;
create table ZLSF_DPT (
    ZID bigint not null,
    ZDEPID nvarchar(100),
    ZSTRID nvarchar(100),
    ZDEP nvarchar(150),
    ZDEPTYP bigint,
    ZADDR nvarchar(150),
    ZDEPCITY bigint,
    ZDEPDITR bigint,
    ZDEPREG bigint,
    ZOPND date,
    ZRENTSQ numeric(10, 2),
    ZTRDSQ numeric(10, 2),
    ZTOTSQ numeric(10, 2),
    ZTMPCLD tinyint,
    ZRENT tinyint,
    ZIANCT tinyint,
    ZRET char(1),
    ZMAN bigint,
    ZCMAN bigint,
    primary key (ZID)
)
--- --[1] select part
with filtered as (
	 	select
			row_number() over (partition by key0 order by key1 desc) rn,
			key0,
			store_datatradingsquare_departmentstore_date tr_square
		from store_departmentstoredate
		where store_datatradingsquare_departmentstore_date is not null
)
select 
	sds.key0,
	store_id_departmentstore dp,
	store_id_store,
	store_name_departmentstore sn,
	store_storetype_store,
	ss.store_address_store,
	store_city_store,
	store_district_store,
	store_region_store,
	store_opendate_store,
	coalesce(store_rentsquare_store, 0),
    coalesce(f.tr_square, 0),
	coalesce(store_totalsquare_store, 0),
	coalesce(store_temporaryclosed_store, 0),
	coalesce(store_rent_store, 0),
	coalesce(store_inactive_departmentstore, 0),
	coalesce(store_retaildepartment_departmentstore::char(1), ''),
    coalesce(store_manager_store, 0),
    coalesce(store_chairman_store,0)
	
from store_departmentstore sds
join store_store ss on sds.store_store_departmentstore = ss.key0
left join filtered f on sds.key0= f.key0 and f.rn = 1

--- --[2] insert part
insert ZLSF_DPT (
    ZID, ZDEPID, ZSTRID, ZDEP, ZDEPTYP, ZADDR, 
    ZDEPCITY, ZDEPDITR, ZDEPREG, ZOPND, 
    ZRENTSQ, ZTRDSQ, ZTOTSQ, ZTMPCLD, ZRENT, ZIANCT, ZRET, ZMAN, ZCMAN
)
values (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
--- --[3] trunc part
truncate table ZLSF_DPT