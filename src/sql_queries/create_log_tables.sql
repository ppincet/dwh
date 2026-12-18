-- script creates all log tables plus status
drop table if exists ZSESSION;
create table ZSESSION (
    ID UNIQUEIDENTIFIER not null,
    PARENTID UNIQUEIDENTIFIER,
    P_START datetime2 not null,
    P_END datetime2 not null,
    COMMAND varchar(50),
    STATUS varchar(20),
    constraint PK_ZSESSION primary key  nonclustered (ID)
);
create clustered index  IX_ZSESSION_P_START on ZSESSION (P_START);
create  nonclustered index IX_ZSESSION_PARENTID on ZSESSION (PARENTID) where PARENTID is not null;
create nonclustered index IX_ZSESSION_STATUS on ZSESSION (STATUS, P_START) include (COMMAND, P_END);

drop table if exists ZLOG;
create table ZLOG (
    SESSIONID UNIQUEIDENTIFIER not null,
    COMMAND varchar(50),
    MSG varchar(max),
    LEVEL varchar(20),
    STAMP datetime2
)


drop table if exists ZMETRIC;
create table ZMETRIC (
    [SESSIONID] UNIQUEIDENTIFIER not null,
    [COMMAND] varchar(50),    
    [LEVEL] varchar(20),
    [DURATION] decimal(12, 3),
    [SIZE] decimal(12, 3),
    [ROWS] bigint,
    [STAMP] datetime2 
)

drop table if exists ZETLLOG;
CREATE TABLE [ZETLLOG](
	[ZTASKNAME] [varchar](100) NOT NULL,
	[ZSTARTWND] [datetime] NOT NULL,
	[ZENDWND] [datetime] NOT NULL,
	[ZLSTPERIOD] [datetime] NULL,
	[ZLSTTREF] [binary](4) NULL,
	[ZLSTRREF] [binary](16) NULL,
	[ZLSTLN] [int] NULL,
	[ZTOTROWS] [int] NULL default 0,
	[ZSTATUS] [varchar](20) NULL,
	[ZUPDATED] [datetime] NULL default getdate(),
	[ZLASTDAY] [date] NULL,
PRIMARY KEY CLUSTERED 
(
	[ZTASKNAME] ASC
)WITH (PAD_INDEX = OFF, 
    STATISTICS_NORECOMPUTE = OFF, 
    IGNORE_DUP_KEY = OFF, 
    ALLOW_ROW_LOCKS = ON, 
    ALLOW_PAGE_LOCKS = ON, 
    OPTIMIZE_FOR_SEQUENTIAL_KEY = OFF) ON [PRIMARY]
) ON [PRIMARY]
