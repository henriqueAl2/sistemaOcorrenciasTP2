Mapa e Visualização de Ocorrências

Responsável: Saeed Al Essa Hamra

Tecnologias:
- HTML
- CSS
- JavaScript
- Leaflet
- OpenStreetMap

Funcionalidades implementadas:
- Exibição do mapa.
- Exibição de ocorrências através de marcadores.
- Informações da ocorrência ao selecionar um marcador.
- Carregamento das ocorrências a partir de JSON.
- Recarregamento das ocorrências sem duplicar marcadores.
- Ajuste automático do mapa para mostrar todas as ocorrências.

Integração:
Atualmente os dados são carregados de occurrences.json.

Quando o backend estiver disponível, alterar OCCURRENCES_URL em app.js para o endpoint fornecido pelo backend.

Dados esperados para cada ocorrência:
- id
- type
- description
- date
- latitude
- longitude