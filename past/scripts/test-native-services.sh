#!/usr/bin/env bash
set -euo pipefail
repo=$(cd "$(dirname "$0")/.." && pwd)
: "${NATIVE_DB_PASSWORD:?请设置专用MySQL测试账号的NATIVE_DB_PASSWORD}"
mysql_host=${NATIVE_MYSQL_HOST:-127.0.0.1}
mysql_port=${NATIVE_MYSQL_PORT:-23306}
mysql_user=${NATIVE_DB_USER:-eleme_native}
export SNAPSHOT_TEST_JDBC_PASSWORD="$NATIVE_DB_PASSWORD"
cd "$repo"
./backend/mvnw -f backend/pom.xml test \
  -Dtest=OrderNameSnapshotJourneyTest \
  "-Dsnapshot.test.jdbc-url=jdbc:mysql://$mysql_host:$mysql_port/order_snapshot_test?allowPublicKeyRetrieval=true&useSSL=false&characterEncoding=UTF-8&serverTimezone=UTC" \
  -Dsnapshot.test.jdbc-driver=com.mysql.cj.jdbc.Driver \
  "-Dsnapshot.test.jdbc-user=$mysql_user" -Dsnapshot.test.init-mode=never \
  "$@"
