--- --[0] create region
drop table if exists ZDOC305;

CREATE TABLE [dbo].[ZDOC305] (
    [ZIDTREF] CHAR (8) NOT NULL,
    [ZIDRREF] CHAR (32) DEFAULT '00000131' NOT NULL,
    [ZPERIOD] DATETIME2 (7) NOT NULL,
    [ZDOCNO] NVARCHAR (50) DEFAULT N'бн' NULL,
    [ZCAGNTTREF] BINARY (4) DEFAULT 0x00000051 NOT NULL,
    [ZCAGNTRREF] BINARY (16) NOT NULL,
    [ZAGRMNTTREF] BINARY (4) DEFAULT 0x00000031 NOT NULL,
    [ZAGRMNTRREF] BINARY (16) NOT NULL,
    [ZSUBJ] NVARCHAR (300) NULL,
    [ZAMNT] NUMERIC (18, 6) NULL,
    [ZPRICE] NUMERIC (18, 5) NULL,
    [ZLNNO] NUMERIC (5, 0) NOT NULL,
    CONSTRAINT [PK_ZDOC305] PRIMARY KEY CLUSTERED ([ZPERIOD] ASC, [ZIDTREF] ASC, [ZIDRREF] ASC, [ZLNNO] ASC) WITH (PAD_INDEX = OFF, STATISTICS_NORECOMPUTE = OFF, IGNORE_DUP_KEY = OFF, ALLOW_ROW_LOCKS = ON, ALLOW_PAGE_LOCKS = ON, OPTIMIZE_FOR_SEQUENTIAL_KEY = OFF) ON [PRIMARY]
) ON [PRIMARY];
;--- --[1] select region
with services as (
select 0x000000a6 tref,
	c._idrref rref
from _reference166 c
join _reference166 p
on c._parentidrref = p._IDRRef
	where 1=1 
	and p._code in (244, 47, 553))
select 
    convert(char(32), _idrref,2),
	dateadd(year, -2000, j._Date_Time),
    case when _number_type = 0x03 then cast(_number_n as varchar(40)) else _number_s end docno,
    _Fld8989_RTRef, 
    _Fld8989_RRRef,
    _Fld8990_RTRef,
    _Fld8990_RRRef,
    --left(_Fld9007, 255) _Fld9007
    _Fld9007,
    _Fld18638,
    _Fld18639,
    _lineno9038
from _documentjournal13332 j
join _document305 d
on j._DocumentRRef = d._IDRRef and j._Date_Time = d._Date_Time
join #Accounts a
on a._accountref = d._Fld8996RRef
join _Document305_VT9037 dvt
on d._IDRRef = dvt._Document305_IDRRef 
join services s on s.tref = dvt._Fld9041_RTRef and s.rref = dvt._Fld9041_RRRef
where 1=1 
    and j._date_time between ? and ?;
--- insert part
 insert ZDOC305
    (ZIDRREF,
    ZPERIOD,
    ZDOCNO,
    ZCAGNTTREF,
    ZCAGNTRREF,
    ZAGRMNTTREF,
    ZAGRMNTRREF,
    ZSUBJ,
    ZAMNT,
    ZPRICE,
    ZLNNO)
values (?,?,?,?,?,?,?,?,?,?,?)



