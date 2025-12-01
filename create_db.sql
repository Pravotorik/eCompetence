CREATE TABLE competence_group (
       id                   INTEGER PRIMARY KEY AUTOINCREMENT,
       name                 VARCHAR(18),
       description          VARCHAR(64)
);

CREATE TABLE expert (
       id                   INTEGER PRIMARY KEY AUTOINCREMENT,
       name                 VARCHAR(18)
);

CREATE TABLE employee (
       id                   INTEGER PRIMARY KEY AUTOINCREMENT,
       name                 VARCHAR(18)
);

CREATE TABLE criteria (
       id                   INTEGER PRIMARY KEY AUTOINCREMENT,
       name                 TEXT,
       group_id             INTEGER,
       FOREIGN KEY (group_id) REFERENCES competence_group(id) ON DELETE SET NULL ON UPDATE SET NULL
);

CREATE TABLE criteria_mark (
       id                   INTEGER PRIMARY KEY AUTOINCREMENT,
       mark_beta            INTEGER,
       published            INTEGER,
       expert_id            INTEGER,
       criteria_id          INTEGER,
       FOREIGN KEY (expert_id) REFERENCES expert(id) ON DELETE SET NULL ON UPDATE SET NULL,
       FOREIGN KEY (criteria_id) REFERENCES criteria(id) ON DELETE SET NULL ON UPDATE SET NULL
);

CREATE TABLE employee_mark (
       id                   INTEGER PRIMARY KEY AUTOINCREMENT,
       mark_min             INTEGER,
       mark_max             INTEGER,
       expert_id            INTEGER,
       employee_id          INTEGER,
       criteria_id          INTEGER,
       FOREIGN KEY (expert_id) REFERENCES expert(id) ON DELETE SET NULL ON UPDATE SET NULL,
       FOREIGN KEY (employee_id) REFERENCES employee(id) ON DELETE SET NULL ON UPDATE SET NULL,
       FOREIGN KEY (criteria_id) REFERENCES criteria(id) ON DELETE SET NULL ON UPDATE SET NULL
);

CREATE TABLE group_mark (
       id                   INTEGER PRIMARY KEY AUTOINCREMENT,
       mark_alfa            INTEGER,
       expert_id            INTEGER,
       group_id             INTEGER,
       FOREIGN KEY (expert_id) REFERENCES expert(id) ON DELETE SET NULL ON UPDATE SET NULL,
       FOREIGN KEY (group_id) REFERENCES competence_group(id) ON DELETE SET NULL ON UPDATE SET NULL
);

CREATE TABLE employee_result (
       id                   INTEGER PRIMARY KEY AUTOINCREMENT,
       cl_result            REAL,
       employee_id          INTEGER,
       group_mark_id        INTEGER,
       FOREIGN KEY (employee_id) REFERENCES employee(id) ON DELETE SET NULL ON UPDATE SET NULL,
       FOREIGN KEY (group_mark_id) REFERENCES group_mark(id) ON DELETE SET NULL ON UPDATE SET NULL
);