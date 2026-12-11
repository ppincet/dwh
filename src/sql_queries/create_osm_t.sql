-- script creates odinass mng tables
drop table if exists ZBFTREG03;
create table  ZBFTREG03 (
    [0CALDAY] date,
    ZBPOSORG char(34),
    ZBFTDEP char(34),
    ZBFT073 decimal(10,3)
);

drop table if exists ZBEMPL;
create table ZBEMPL (
    ZBGUID char(34),
    ZBFT024 nvarchar(256),
    ZBEMPL nvarchar(10),
    ZBFT001 char(1),
    ZBFT009 char(34),
    ZBFT010 date,
    ZBFT011 date,
    ZBFT012 date,
    ZBFT013 date,
    ZBFT014 char(34),
    ZBFT015 char(34),
    [0COMP_CODER] char(34),
    ZBFT016 char(34) ,
    ZBFT017 char(34),
    ZBFT018 char(34),
    ZBFT019 char(34),
    ZBFT020 char(34),
    ZBFT021 decimal(4,1),
    ZBFT022 char(34),
    ZBFT023 decimal

);

drop table if exists ZBPOSORG;
create table ZBPOSORG (
    ZBGUID char(34),
    ZBPOSORG nvarchar(9),
    ZBPPOSORG nvarchar(150),
    ZBFT001 char(1)
);

drop table if exists ZBPOSDEP;
create table ZBPOSDEP (
    ZBGUID char(34),
    ZBFT024 nvarchar(256),
    ZBPOSDEP nvarchar(9),
    ZBPPOSDEP nvarchar(150),
    ZBFT001 char(1),
    ZBPOSORG char(34)
);

drop table if exists ZBWAGTP_DEP;
create table ZBWAGTP_DEP(
    ZBGUID char(34),
    ZBFT024 nvarchar(256),
    ZBWAGTP nchar(5),
    ZBDWAGTP nvarchar(150),
    ZBFT001 char(1),
    ZBFT003 nchar(34),
    ZBFT004 nchar(34),
    ZBFT025 nchar(34),
    ZBFT005 nchar(34),
    ZBFT006 nchar(34),
    ZBFT007 nchar(34)
);

drop table if exists ZBWAGTP_MAIN;
create table ZBWAGTP_MAIN(
    ZBGUID char(34),
    ZBFT024 nvarchar(256),
    ZBWAGTP nchar(5),
    ZBDWAGTP nvarchar(150),
    ZBFT001 char(1),
    ZBFT002 nchar(34),
    ZBFT003 nchar(34),
    ZBFT004 nchar(34),
    ZBFT005 nchar(34),
    ZBFT006 nchar(34),
    ZBFT007 nchar(34)
);
drop table if exists ZBFTREG01;
create table  ZBFTREG01 (
    [0CALDAY] date,
    ZBPOSORG char(34), 
    ZBPOSDEP char(34),
    ZBFTDEP char(34),
    [0CURRENCY] char(34),
    ZBFT037 char(34),
    ZBFT038 decimal(18, 2),
    ZBFT039 decimal(8, 4),
    ZBFT040 decimal(7, 4),
    ZBFT041 decimal(12, 4),
    ZBFT042 decimal(12, 4),
    ZBFT043 decimal(12, 4),
    ZBFT044 decimal(12, 4),
    ZBFT045 decimal(12, 4),
    ZBFT046 decimal(12, 4),
    ZBFT047 decimal(12, 4),
    ZBFT048 decimal(12, 4),
    ZBFT049 decimal(12, 4),
    ZBFT050 decimal(12, 4),
    ZBFT051 decimal(8, 5),
    ZBFT052 decimal(18, 2),
    ZBFT053 decimal(5, 2),
    ZBFT054 decimal(12, 4),
    ZBFT055 decimal(12, 4),
    ZBFT056 decimal(18, 4),
    ZBFT057 char(34),
    ZBFT058 decimal(18, 2),
    ZBFT059 decimal(18, 2),
    ZBFT060 char(34)
);
drop table if exists ZBFTREG02;
create table  ZBFTREG02 (
    [0CALDAY] date,
    ZBWAGTP char(34),
    ZBPOSORG char(34),
    ZBPOSDEP char(34),
    ZBFTDEP char(34),
    ZBFT061 char(34),
    ZBFT062 char(34),
    ZBFT063 char(34),
    ZBFT064 char(34),
    ZBFT065 char(34),
    ZBFT066 char(34),
    ZBFT067 decimal(15, 2),
    ZBFT068 decimal(15, 2),
    ZBFT069 decimal(15, 2),
    ZBFT070 decimal(15, 2),
    ZBFT071 decimal(15, 2),
    ZBFT072 decimal(15, 2)
);

drop table if exists ZBFTDEP;
create table ZBFTDEP(
    ZBGUID char(34),
    ZBFT024 nvarchar(256),
    ZBFTDEP nchar(9),
    ZBFTDEPD nvarchar(150),
    ZBFT001 char(1),
    ZBFTDEPP char(34),
    ZBFT026 char(1),
    ZBGN117 char(34),
    ZBFT027 nvarchar(11),
    ZBFT028 nvarchar(150),
    ZBGN026 char(34),
    ZBGN025 char(34),
    ZBGN023 char(34),
    ZBFT029 char(34),
    ZBFT030 char(34),
    ZBFT031 decimal(5,2),
    ZBFT032 decimal(5,2),
    ZBFT033 char(1),
    ZBFT034 char(34),
    ZBFT035 char(34),
    ZBFT036 char(1)
);

drop table if exists ZBFTREP01;
create table ZBFTREP01 (
    ZBWAGTP char(34),
    [0COMP_CODE] char(34),
    ZBFT074 char(34),
    [0CALMONTH] date,
    ZBFTDEP char(34),
    ZBFT009 char(34),
    ZBFT075 decimal(18 ,4),
    ZBFT076 decimal(18, 4),
    ZBFT077 decimal(18, 4)
);

