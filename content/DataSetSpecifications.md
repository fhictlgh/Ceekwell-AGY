Datasets:

### 1. StudentResults

(1 table dataset)

create table results (
    studentno int,
    education char(5),
    course varchar(6),
    quarter int,
    result decimal(3,1),
    constraint pk_results primary key (studentno, course, quarter)
);

### 2. CustomerSales

(6 table dataset):

create table employee (
    empno integer,
    name varchar(255),
    constraint pk_employee primary key (empno)
);

create table salesregion (
    regioncode varchar(5),
    regiondesc varchar(128),
    pcbegin integer,
    pcend integer,
    regionmgr integer,
    constraint pk_salesregion primary key (regioncode),
    constraint fk_salesregion_employee foreign key (regionmgr) references employee(empno)
);

create table customer (
    custno integer,
    name varchar(255),
    address varchar(12),
    city varchar(255),
    constraint pk_customer primary key (custno)
);

create table custorder (
    orderno integer,
    custno integer,
    salesrep integer,
    orderdate smalldatetime,
    deliverydate smalldatetime,
    paydate smalldatetime,
    constraint pk_custorder primary key (orderno),
    constraint fk_custorder_customer foreign key (custno) references customer(custno),
    constraint fk_custorder_employee foreign key (salesrep) references employee(empno)
);

create table product (
    prodno integer,
    proddesc varchar(255) not null,
    catcode varchar(32) not null,
    constraint pk_product primary key (prodno)
);

create table orderline (
    orderno integer,
    prodno integer,
    quantity integer,
    price numeric(8,2),
    linetotal numeric(8,2),
    constraint pk_orderline primary key (orderno, prodno),
    constraint fk_orderline_custorder foreign key (orderno) references custorder(orderno),
    constraint fk_orderline_product foreign key (prodno) references product(prodno)
);

### 3. ProjectOrganisation

(6 table dataset):

create table Customer (
    CustNo int,
    Name varchar(60) not null,
    Address varchar(60) not null,
    City varchar(60) not null,
    constraint pk_customer primary key(CustNo)
);

create table Department (
    DeptNo int,
    DeptName varchar(60) not null,
    EmpNo int,
    constraint pk_afdeling primary key(DeptNo),
    constraint uq_empno unique(EmpNo)
);

create table Employee (
    EmpNo int,
    Name varchar(60),
    TelNo char(12),
    DeptNo int,
    constraint pk_employee primary key(EmpNo),
    constraint fk_employee_department foreign key (DeptNo) references Department(DeptNo)
);

create table Project (
    ProjID int,
    ProjName varchar(60) not null,
    StartDate date,
    EndDate date,
    CustNo int not null,
    EmpNo int,
    ParentProjID int,
    constraint pk_project primary key(ProjID),
    constraint fk_project_customer foreign key(CustNo) references Customer(CustNo),
    constraint fk_project_employee foreign key(EmpNo) references Employee(EmpNo),
    constraint fk_project_parentprojid foreign key(ParentProjID) references Project(ProjID)
);

create table Task (
    TaskNo int,
    ProjID int not null,
    AmountHours int,
    constraint pk_task primary key(TaskNo, ProjID),
    constraint fk_task_projid foreign key(ProjID) references Project(ProjID)
);

create table Assignment (
    EmpNo int,
    ProjID int,
    TaskNo int,
    WeekNo int,
    AmountHours int,
    constraint pk_assignment primary key(EmpNo, ProjID, TaskNo, WeekNo),
    constraint fk_assignment_task foreign key(TaskNo, ProjID) references Task(TaskNo, ProjID),
    constraint fk_assignment_employee foreign key(EmpNo) references Employee(EmpNo)
);

