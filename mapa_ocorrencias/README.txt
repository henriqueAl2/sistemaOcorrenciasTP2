Mapa, Registro e Visualização de Ocorrências

Responsável: Saeed Al Essa Hamra

Tecnologias:
- HTML
- CSS
- JavaScript
- Leaflet
- OpenStreetMap
- API REST em Flask

Funcionalidades implementadas:
- Exibição do mapa interativo.
- Exibição de ocorrências através de marcadores.
- Informações da ocorrência ao selecionar um marcador.
- Carregamento das ocorrências diretamente do backend.
- Recarregamento das ocorrências sem duplicar marcadores.
- Ajuste automático do mapa para mostrar as ocorrências carregadas.
- Formulário para registro de novas ocorrências.
- Captura da localização atual através do GPS do navegador.
- Envio de novas ocorrências para o backend via POST.
- Atualização do mapa após o registro de uma nova ocorrência.

Integração com o backend:
As ocorrências são carregadas através do endpoint:

http://127.0.0.1:8001/api/occurrences

O frontend utiliza:

GET /api/occurrences
para consultar e exibir as ocorrências existentes no mapa.

POST /api/occurrences
para registrar novas ocorrências com dados do usuário, tipo, descrição, endereço e coordenadas GPS.

Dados utilizados na visualização:
- id
- tipo
- descricao
- data
- latitude
- longitude
- status

Dados enviados no registro:
- usuario_cpf
- tipo
- descricao
- endereco
- data
- latitude
- longitude
- tipo_ocorrencia_id

Fluxo de funcionamento:
1. O usuário preenche os dados da ocorrência.
2. O navegador obtém a localização GPS atual.
3. O frontend envia os dados para o backend.
4. O backend registra a ocorrência no banco de dados.
5. Após o registro, o mapa é atualizado e exibe a nova ocorrência.