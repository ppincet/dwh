drop table if exists ZLSF_FACT_STG;
CREATE TABLE [dbo].[ZLSF_FACT_STG](
	[DS] [bigint] NOT NULL,
	[SID] [bigint] NOT NULL,
	[N_MAT] [decimal](18, 4) NULL,
	[NETW] [decimal](18, 4) NULL,
	[GROSSW] [decimal](18, 4) NULL,
	[VOL] [decimal](18, 4) NULL,
	[N_SUM] [decimal](18, 4) NULL,
	[R_VAT] [decimal](18, 4) NULL,
	[B_VAT] [decimal](18, 4) NULL,
	[BASE] [decimal](18, 4) NULL,
	[DT_V] [date] NULL,
	[ISRET] [int] NULL,
	[OP] [bigint] NULL,
	[IDX] [int] NULL
) ON [PRIMARY];

CREATE TABLE [dbo].[ZLSF_FACT](
	[ZID] [bigint] IDENTITY(1,1) NOT NULL,
	[ZDS] [bigint] NOT NULL,
	[ZSID] [bigint] NOT NULL,
	[ZQNT] [decimal](18, 4) NULL,
	[ZNETW] [decimal](18, 4) NULL,
	[ZGROSSW] [decimal](18, 4) NULL,
	[ZVOL] [decimal](18, 4) NULL,
	[ZRV_SUM] [decimal](18, 4) NULL,
	[ZR_SUM] [decimal](18, 4) NULL,
	[ZRV_PRICE] [decimal](18, 4) NULL,
	[ZR_PRICE] [decimal](18, 4) NULL,
	[ZBV_SUM] [decimal](18, 4) NULL,
	[ZB_SUM] [decimal](18, 4) NULL,
	[ZBV_PRICE] [decimal](18, 4) NULL,
	[ZB_PRICE] [decimal](18, 4) NULL,
	[ZVAT] [decimal](5, 2) NULL,
	[ZGROSSIN] [decimal](18, 4) NULL,
	[ZGROSSIN_P] [decimal](18, 4) NULL,
	[ZMARKUP] [decimal](18, 4) NULL,
	[ZPERIOD] [date] NULL,
	[ZRET] [int] NULL,
	[ZOP] [bigint] NULL
) ON [PRIMARY];