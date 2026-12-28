#!/usr/bin/env bash
set -euo pipefail
repo=$(cd "$(dirname "$0")/.." && pwd)
: "${NATIVE_DB_PASSWORD:?请设置专用MySQL测试账号的NATIVE_DB_PASSWORD}"
: "${NATIVE_RABBIT_PASSWORD:?请设置专用RabbitMQ测试账号的NATIVE_RABBIT_PASSWORD}"
mysql_host=${NATIVE_MYSQL_HOST:-127.0.0.1}
mysql_port=${NATIVE_MYSQL_PORT:-23306}
mysql_user=${NATIVE_DB_USER:-eleme_native}
export ELEME_NATIVE_TESTS=true
export EVOLUTION_TEST_JDBC_PASSWORD="$NATIVE_DB_PASSWORD"
export SNAPSHOT_TEST_JDBC_PASSWORD="$NATIVE_DB_PASSWORD"
cd "$repo"
./backend/mvnw -f backend/pom.xml test \
  -Dtest=EvolutionJourneyTest,QuoteAndStockJourneyTest,RuleConfigurationJourneyTest,AdminOperationsJourneyTest,OrderNameSnapshotJourneyTest,NativeInfrastructureJourneyTest \
  "-Devolution.test.jdbc-url=jdbc:mysql://$mysql_host:$mysql_port/eleme_evolution_test?allowPublicKeyRetrieval=true&useSSL=false&characterEncoding=UTF-8&serverTimezone=UTC" \
  -Devolution.test.jdbc-driver=com.mysql.cj.jdbc.Driver \
  "-Devolution.test.jdbc-user=$mysql_user" -Devolution.test.init-mode=never \
  "-Dsnapshot.test.jdbc-url=jdbc:mysql://$mysql_host:$mysql_port/order_snapshot_test?allowPublicKeyRetrieval=true&useSSL=false&characterEncoding=UTF-8&serverTimezone=UTC" \
  -Dsnapshot.test.jdbc-driver=com.mysql.cj.jdbc.Driver \
  "-Dsnapshot.test.jdbc-user=$mysql_user" -Dsnapshot.test.init-mode=never \
  "-Dnative.test.jdbc-url=jdbc:mysql://$mysql_host:$mysql_port/eleme_infrastructure_test?allowPublicKeyRetrieval=true&useSSL=false&characterEncoding=UTF-8&serverTimezone=UTC" \
  "-Dnative.test.jdbc-user=$mysql_user" \
  "-Dnative.test.redis-host=${NATIVE_REDIS_HOST:-127.0.0.1}" \
  "-Dnative.test.redis-port=${NATIVE_REDIS_PORT:-26379}" \
  "-Dnative.test.redis-database=${NATIVE_REDIS_DATABASE:-14}" \
  "-Dnative.test.rabbit-host=${NATIVE_RABBIT_HOST:-127.0.0.1}" \
  "-Dnative.test.rabbit-port=${NATIVE_RABBIT_PORT:-25679}" \
  "-Dnative.test.rabbit-user=${NATIVE_RABBIT_USER:-eleme_native}" \
  "-Dnative.test.rabbit-vhost=${NATIVE_RABBIT_VHOST:-eleme-native-test}" \
  "$@"
