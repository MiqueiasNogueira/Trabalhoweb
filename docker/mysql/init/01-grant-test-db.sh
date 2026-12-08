#!/bin/sh
# Concede ao usuário da aplicação permissão restrita exclusivamente ao banco
# temporário de testes do Django (`test_<MYSQL_DATABASE>`), escapando `_` e `%`
# para que o MySQL não os interprete como curingas LIKE no GRANT, sem conceder
# privilégios globais nem expor credenciais root ao container Django.
(
  set -eu
  if [ -n "${MYSQL_USER:-}" ] && [ -n "${MYSQL_DATABASE:-}" ]; then
    ESCAPED_TEST_DB=$(printf '%s' "test_${MYSQL_DATABASE}" | sed 's/\\/\\\\/g; s/_/\\_/g; s/%/\\%/g')
    MYSQL_PWD="${MYSQL_ROOT_PASSWORD}" mysql --protocol=socket -u root <<EOSQL
GRANT ALL PRIVILEGES ON \`${ESCAPED_TEST_DB}\`.* TO '${MYSQL_USER}'@'%';
FLUSH PRIVILEGES;
EOSQL
  fi
)
