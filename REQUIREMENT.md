# Nightwatch 요구사항

이 문서는 이 프로젝트가 무엇을 해야 하는지를 정의한다. 구현하는 방법은 이 문서에서 다루지 않는다.

## 범위

Nightwatch는 외부에서 만들어진 테스트 결과를 수집하는 데에서 그치지 않고, 테스트를 직접 투입하고 그 결과를 기록하는 동작까지 수행한다.

## 기능 요구사항

### 공통

- **FR-1**: `integration`과 `integration-ftl` 두 저장소에 대해 commit sha별로 정보를 표시한다. 표시하는 정보와 수행하는 workflow는 저장소마다 다르다.
- **FR-12**: build와 테스트의 투입, 결과의 수집은 매일 밤 12시에 시작하며, 그 하루 동안 두 저장소에 새로 올라온 commit을 대상으로 한다. `integration-ftl`의 regression 결과(FR-7)는 commit마다 달라지는 추이를 보는 것이 중요하므로, 새로 올라온 모든 commit에 대해 빠짐없이 수집한다. `integration`의 build와 테스트(FR-3 ~ FR-5), `integration-ftl`의 Sync(FR-11)는 가장 최신 commit에서 문제가 없으면 그보다 이전의 commit에 대해서는 수행하지 않아도 된다. 두 저장소 사이의 submodule Sync(FR-13)는 commit마다 수행하지 않고, 두 저장소 각각의 전날 마지막 commit을 기준으로 하루에 한 번 측정한다.

### integration

- **FR-2**: `integration`의 commit sha마다, `integration`에서 관리하는 모든 제품 구성에 대해 정보를 표시한다. 제품 구성은 미리 지정되어 있으며 최대 11개다.
- **FR-3**: arm build를 투입하고, 대시보드는 제품 구성마다 build가 성공했는지를 표시한다.
- **FR-4**: 외부 testbed에 테스트를 투입하고, 대시보드는 제품 구성마다 그 결과(성공, 실패)를 표시한다.
- **FR-5**: 자체적인 fpga 테스트를 수행하고, 대시보드는 그 결과를 표시한다. fpga 테스트는 전체 제품 구성이 아니라, 따로 지정한 제품 구성에 대해서만 수행한다.
- **FR-6**: FR-3부터 FR-5까지의 build와 테스트는 새로 만들지 않고, 미리 만들어 놓은 기존 자동화 도구(플러그인 스킬)를 활용하여 투입한다.

### integration-ftl

- **FR-7**: `integration-ftl`의 commit sha마다, 별도의 testbed에 이미 투입되어 있는 regression의 결과를 수집하여 제품 구성별로 대시보드에 표시한다. `integration-ftl`의 제품 구성 목록은 FR-2의 `integration` 제품 구성 목록과 일부 다를 수 있다. 이 testbed는 FR-4의 외부 testbed와는 다른 것이며, Nightwatch는 여기에 테스트를 투입하지 않고 결과만 수집한다. regression은 제품 구성마다 전체 테스트의 수가 정해져 있으므로, 결과는 성공과 실패의 두 가지로 나누지 않고, 성공한 테스트의 수, 실패한 테스트의 수, 전체 테스트의 수로 표시한다. 실패한 테스트가 있는 제품 구성에 대해서는 어떤 테스트가 실패했는지 확인할 수 있어야 한다.
- **FR-11**: `integration-ftl`의 commit sha마다 Sync의 결과를 대시보드에 표시한다. Sync는 `integration-ftl`의 형상을 `integration`에 반영했을 때 문제가 있는지를 나타낸다. Sync의 결과는 제품 구성별로 나누지 않고 commit마다 성공 또는 실패 하나로 표시하며, 실패한 경우에는 그 원인을 확인할 수 있어야 한다. 원인의 예로는 특정 제품 구성의 arm build 실패, testbed 테스트 실패, iomonkey 실패가 있다. 이 Sync는 FR-13의 submodule Sync와 별개이며, 함께 유지한다.

### 두 저장소 사이의 submodule Sync

- **FR-13**: `integration`과 `integration-ftl`은 같은 submodule들을 가지고 있으며, submodule마다 최신 변경점이 두 저장소 가운데 한쪽에 먼저 들어온다(예: FTL은 `integration-ftl`에, HAL과 Shared는 `integration`에 먼저 들어온다). 측정일마다, 두 저장소 각각의 전날 마지막 commit의 형상을 기준으로 다음의 두 가지를 표시한다.
  - 판정: 한 저장소에 먼저 들어온 submodule의 최신 변경점을 다른 저장소에 반영했을 때 문제가 없는지를 나타낸다. 판정은 변경점을 받는 저장소의 SOP에 따라 내리며, 방향마다(`integration-ftl`에서 `integration`으로, `integration`에서 `integration-ftl`로) 하나씩 따로 표시한다. 문제가 있는 경우에는 그 원인을 확인할 수 있어야 한다.
  - 반영: 그 변경점을 받는 저장소에 실제로 반영하여 sync를 맞추었는지를 나타낸다. 반영 여부는 판정과 구분하여 submodule마다 따로 표시한다.

### 대시보드

- **FR-8**: 대시보드는 로고 또는 심볼을 표시하고, 그 옆에 `Nightwatch`라는 문구를 표시한다.
- **FR-9**: 대시보드는 `integration`의 결과와 `integration-ftl`의 결과를 서로 구분하여 따로 보여준다. `integration-ftl`의 regression(FR-7)과 Sync(FR-11)는 한 화면에 함께 보여주되, 서로 구분되어 보여야 한다. 두 저장소 사이의 submodule Sync(FR-13)는 두 저장소의 결과와 구분하여 별도의 화면에 보여주며, 측정일을 최신 순으로 나열한다.
- **FR-10**: 대시보드는 저장소마다 최근 20개의 commit에 대한 결과를 화면 상단부터 최신 순으로 보여준다. 스크롤을 내리면 그보다 오래된 commit의 결과도 볼 수 있어야 한다.

## 설계에서 결정할 사항

- FR-6의 기존 자동화 도구를 어떤 방법으로 트리거할지는 설계에서 결정한다.
