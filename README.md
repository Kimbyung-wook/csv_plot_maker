# CSV Plot Maker

CSV 데이터를 불러와 여러 개의 subplot으로 구성된 그래프를 그리는 데스크톱 분석 도구입니다. 여러 CSV 파일을 동시에 열어 파일별로 색이 구분된 데이터를 한 subplot에도 자유롭게 섞어 비교할 수 있고, 컬럼을 여러 subplot에 중복 선택해 시리즈로 추가하고, 시리즈별 색상/선모양/마커/굵기를 즉시 바꾸고, subplot마다 이중 Y축과 축 라벨을 설정할 수 있습니다. 레이아웃 탭을 여러 개 두어 탭마다 다른 subplot 구성을 만들고, 모든 탭 또는 탭 하나 단위로 저장·불러올 수 있습니다. 수십만~수백만 행 규모의 CSV도 빠르게 로딩·렌더링하도록 만들어졌습니다.

**현재 버전: v1.13.3** (2026-12-06) — 버전별 변경 이력은 프로그램의 Info → Version History 메뉴 참고.

**프로그램 사용 방법(화면 구성, CSV 불러오기, 데이터 추가, 축/스타일 설정, 레이아웃 저장 등)은 [howtouse.md](howtouse.md)를 참고하세요.** 전체 요구사항과 설계 배경은 [DESIGN.md](DESIGN.md)를 참고하세요.

## 요구 사항

- Python 3.12.10 (개발/검증 기준 버전, 프로젝트 루트 `.python-version`에 고정 -- `uv`는 이 버전을 자동으로 사용). 코드 자체는 Python 3.10 이상에서 동작하도록 작성되어 있습니다.
- Windows에서 개발/검증됨. PySide6·pyqtgraph·polars 모두 Linux용 wheel을 제공하므로 소스로 실행하는 것은 Linux에서도 가능할 것으로 예상되지만, 아직 별도로 빌드/검증하지는 않았습니다. Linux용 standalone 실행 파일은 Linux 환경(WSL/Docker/실제 Linux 머신)에서 PyInstaller를 직접 실행해야 만들 수 있습니다 — PyInstaller는 크로스컴파일을 지원하지 않습니다.

## 설치 및 실행

### uv 사용 (권장)

```powershell
uv sync
uv run csv-plot-maker
```

### pip 사용

```powershell
py -3.12 -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt       # 실행만 할 때
pip install -r requirements-dev.txt   # 빌드(PyInstaller)·테스트(pytest)까지 할 때 (requirements.txt 포함)
python -m csv_plot_maker.main
```

pip 환경에서는 아래 테스트/빌드 명령의 `uv run`을 빼고 실행하면 됩니다 (예: `pytest -q`, `pyinstaller "CSV Plot Maker.spec" --noconfirm --clean`).

`requirements.txt`/`requirements-dev.txt`는 `uv.lock`과 같은 버전을 Python 3.12.10 / Windows 기준으로 고정한 것입니다. 의존성을 바꾼 뒤에는 다시 만들어 주세요:

```powershell
uv export --frozen --no-dev --no-hashes --no-emit-project -o lock_run.txt
uv export --frozen --all-groups --no-hashes --no-emit-project -o lock_all.txt
uv pip compile lock_run.txt --python-version 3.12.10 --python-platform windows --no-header --no-annotate
uv pip compile lock_all.txt --python-version 3.12.10 --python-platform windows --no-header --no-annotate
```

(앞의 결과는 `requirements.txt`의 `-e .` 아래에, 뒤의 결과 중 앞에 없는 항목은 `requirements-dev.txt`의 `-r requirements.txt` 아래에 넣습니다.)

## 개발자용

### 테스트

```powershell
$env:QT_QPA_PLATFORM = "offscreen"
uv run pytest -q
```

GUI를 실제로 띄우지 않는 헤드리스 테스트를 위해 `QT_QPA_PLATFORM=offscreen`을 사용합니다.

`tests/test_docs.py`는 문서 검사입니다: 문서 사이 링크·앵커, 문서에 적힌 저장소 경로, 아래 프로젝트 구조의 파일 목록, `CHANGELOG.md` 양식(반영 안 된 ☐가 있으면 실패), 버전 번호(`_version.py`, `pyproject.toml`, `uv.lock`, `CHANGELOG.md`, 문서 상단 버전 줄)가 서로 맞는지 확인합니다. 커밋 전에는 위 명령 하나가 모두 통과해야 합니다.

### 합성 CSV 생성 (성능 테스트용)

```powershell
uv run python scripts/gen_synthetic_csv.py
```

대용량(수백만 행) CSV를 만들어 로딩/렌더링 성능을 확인할 때 사용합니다.

## Windows 실행 파일(standalone .exe) 빌드

```powershell
uv add --dev pyinstaller   # 최초 1회
uv run pyinstaller "CSV Plot Maker.spec" --noconfirm --clean              # onedir (기본)
uv run pyinstaller "CSV Plot Maker.spec" --noconfirm --clean -- --onefile  # 단일 실행 파일
```

- 빌드 설정은 저장소에 포함된 `CSV Plot Maker.spec` 하나에 들어 있으며, 기본은 **onedir** 형식입니다: 실행 파일 하나가 아니라 exe + 의존 파일 폴더로 생성합니다. PySide6가 LGPLv3이므로 `--onefile`로 모든 것을 하나의 실행 파일에 정적으로 압축하면 라이선스 경계가 모호해질 수 있어 onedir을 기본으로 사용합니다.
- onedir 결과물은 `dist\CSV Plot Maker\CSV Plot Maker.exe`이며, `dist\CSV Plot Maker` 폴더 전체를 그대로 옮기면 Python 설치 없이 다른 Windows PC에서도 실행됩니다.
- 단일 실행 파일이 필요하면 맨 끝에 `-- --onefile`을 붙입니다 (`--` 뒤의 인자는 PyInstaller가 아니라 `.spec`이 읽습니다). 결과물은 `dist\CSV Plot Maker.exe` 하나이며, 실행할 때마다 임시 폴더에 압축을 풀기 때문에 onedir보다 시작이 느립니다.
- `BUILD_DATE`(창 제목에 표시되는 빌드일자)는 위 `.spec` 빌드 시 오늘 날짜로 자동 기록되므로 수동으로 갱신할 필요가 없습니다 -- `CSV Plot Maker.spec` 맨 위에서 빌드할 때마다 `src/csv_plot_maker/_version.py`를 직접 고쳐씁니다.
- 주의: `uv run pyinstaller ... src\csv_plot_maker\main.py`처럼 `.spec` 대신 스크립트를 지정해 빌드하면 PyInstaller가 `CSV Plot Maker.spec`을 새로 만들어 **덮어쓰므로** 위 빌드일자 자동 기록 코드와 onedir 설정이 사라집니다. 반드시 `.spec`으로 빌드하세요.
- `__version__`(버전 번호)은 여전히 기능이 바뀔 때마다 `src/csv_plot_maker/_version.py`와 `pyproject.toml`을 함께 손으로 올려주세요 -- 버전업 시점은 사람이 판단할 부분이라 자동화하지 않았습니다.

## 프로젝트 구조

```
src/csv_plot_maker/
  main.py                    # QApplication 진입점
  _version.py                # 창 제목에 표시되는 버전/빌드일자, Info 메뉴 버전 히스토리 목록
  data/
    loader.py                 # polars 기반 CSV 로딩 (스키마 peek + 백그라운드 전체 로드)
    column_store.py           # 컬럼별 numpy 배열 캐시
    header_trim.py            # 긴 컬럼 이름을 키워드 목록 기준으로 줄여 표시(Header Trimming)
  models/
    data_source.py             # DataSource/SourceRef: 열려 있는 CSV 파일 하나의 정체성(경로/닉네임/색상, 레이아웃에는 경로 제외)
    series.py                  # Series: Y 컬럼, 자기 파일 기준 X 컬럼/오프셋, 축, 스타일
    subplot.py                 # SubplotConfig: subplot 하나의 설정(라벨, Y 범위, 시리즈 목록)
    project.py                 # ProjectState: 레이아웃 탭 하나의 상태(탭 이름, 그리드, subplot), 열린 파일 목록·정합성 관리
    serialization.py           # 레이아웃 JSON 저장/불러오기 (여러 탭 형식/탭 하나 형식, 구버전 레이아웃 마이그레이션 포함)
    source_matching.py         # 레이아웃을 불러올 때 저장된 CSV 자리를 지금 열린 CSV에 짝짓기 (순서대로/사용자 지정, 중복 검사)
  ui/                          # 메인 창, 레이아웃 탭(layout_tab_widget.py), CSV 매칭 창(source_match_dialog.py), 큰 파일 일부 컬럼 읽기 창(partial_load_dialog.py), 시리즈를 곡선으로 그리기·화면 범위 저장/복원(series_plotting.py), 레이아웃·탭 파일 저장/불러오기(layout_io.py), 좌측 CSV 패널, 우측 설정 패널 등 Qt 위젯
  plotting/                    # pyqtgraph 기반 subplot grid 렌더링 (그래프 항목 지연 삭제 deferred_delete.py 포함)
  utils/
    workers.py                 # QThreadPool 백그라운드 작업 헬퍼
tests/                          # pytest 스위트
scripts/                        # 합성 CSV 생성, 수동 스모크 테스트 스크립트
```

## 라이선스 관련 참고

PySide6는 LGPLv3로 배포됩니다. 동적 링크 조건 하에서는 상업적 배포에도 일반적으로 문제가 없으나, 이 프로젝트를 상업적으로 배포할 계획이 있다면 라이선스 조건을 별도로 검토하세요.
