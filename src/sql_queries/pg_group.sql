--- --[0] select region
select
	DS ZDS,
	SID ZSID,
	--BARC ZBARC,
	cast(sum(N_MAT) as numeric(18,4)) ZQNT,
	cast(sum(NETW) as numeric(18,4)) ZNETW,
	cast(sum(GROSSW) as numeric(18,4)) ZGROSSW,
	cast(sum(VOL) as numeric(18,4)) ZVOL,
	cast(sum(N_SUM) as numeric(18,4)) ZRV_SUM,
	cast(sum(N_SUM - N_SUM * R_VAT /(100.0 + R_VAT)) as numeric(18,4))  ZR_SUM,
	cast(sum(N_SUM) / sum(N_MAT) as numeric(18,4)) ZRV_PRICE,
	cast((sum(N_SUM - N_SUM * R_VAT /(100.0 + R_VAT))) / sum(N_MAT) as numeric(18,4)) ZR_PRICE,
	cast(sum(BASE * (1.0 + coalesce(B_VAT, 0) / 100.0)) as numeric(18,4)) ZBV_SUM,
	cast(sum(BASE) as numeric(18,4)) ZB_SUM,
	cast(sum(BASE * (1.0 + coalesce(B_VAT, 0) / 100.0)) / nullif(sum(N_MAT), 0) as numeric(18, 4)) ZBV_PRICE,
	cast(sum(BASE) / sum(N_MAT) as numeric(18,4)) ZB_PRICE,
	cast(sum(N_SUM) / (sum(N_SUM - N_SUM * R_VAT /(100.0 + R_VAT))) - 1 as numeric(18,4)) ZVAT,
	cast(sum(N_SUM - N_SUM * R_VAT /(100.0 + R_VAT) - BASE) as numeric(18,4)) ZGROSSIN,
	cast(sum(N_SUM - N_SUM * R_VAT /(100.0 + R_VAT) - BASE) / nullif(sum(N_SUM - N_SUM * R_VAT /(100 + R_VAT)),0) as numeric(18, 4)) ZGROSSIN_P,
	cast((sum(N_SUM - N_SUM * R_VAT /(100.0 + R_VAT) - BASE)) / sum(BASE) as numeric(18, 4)) ZMARKUP,
	DT_V ZPERIOD,
	ISRET ZRET,
	OP ZOP
from  ZLSF_FACT_STG f 
where 1=1 
	and DT_V = ?

group by DT_V,
	DS,
	SID,
--	BARC,
	OP,
    ISRET
--- --[1] insert region
insert ZLSF_FACT (
    ZDS,
    ZSID,
    ZQNT,
    ZNETW,
    ZGROSSW,
    ZVOL,
    ZRV_SUM,
    ZR_SUM,
    ZRV_PRICE,
    ZR_PRICE,
    ZBV_SUM,
    ZB_SUM,
    ZBV_PRICE,
    ZB_PRICE,
    ZVAT,
    ZGROSSIN,
    ZGROSSIN_P,
    ZMARKUP,
    ZPERIOD,
    ZRET,
    ZOP
) values (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)

--- --[2] delete region
delete ZLSF_FACT where ZPERIOD = ?