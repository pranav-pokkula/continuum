#!/bin/sh
set -eu
for mode in split atomic
do
  db="$mode.db"
  sqlite3 -batch -bail "$db" "CREATE TABLE item(id INTEGER PRIMARY KEY, name TEXT, qty INTEGER); INSERT INTO item VALUES(1,'pump',30),(2,'valve',12); CREATE TABLE search(id INTEGER PRIMARY KEY, label TEXT); INSERT INTO search SELECT id,name FROM item;"
  if test "$mode" = split
  then sqlite3 -batch -bail "$db" 'DELETE FROM search;'
  else sqlite3 -batch -bail "$db" 'BEGIN IMMEDIATE; DELETE FROM search;'
  fi
  for phase in stopped rebuilt
  do
    if test "$phase" = rebuilt
    then sqlite3 -batch -bail "$db" 'BEGIN IMMEDIATE; DELETE FROM search; INSERT INTO search SELECT id,upper(name) FROM item; COMMIT;'
    fi
    sqlite3 -batch -bail "$db" "SELECT json_object('check','$mode.$phase','verdict',CASE WHEN (SELECT group_concat(entry) FROM (SELECT id||'='||name||'='||qty AS entry FROM item ORDER BY id))='1=pump=30,2=valve=12' AND (SELECT coalesce(group_concat(entry),'empty') FROM (SELECT id||'='||label AS entry FROM search ORDER BY id))=CASE WHEN '$phase'='rebuilt' THEN '1=PUMP,2=VALVE' WHEN '$mode'='split' THEN 'empty' ELSE '1=pump,2=valve' END THEN 'PASS' ELSE 'FAIL' END,'observed',(SELECT coalesce(group_concat(entry),'empty') FROM (SELECT id||'='||label AS entry FROM search ORDER BY id)),'items',(SELECT group_concat(entry) FROM (SELECT id||'='||name||'='||qty AS entry FROM item ORDER BY id)));"
  done
done
