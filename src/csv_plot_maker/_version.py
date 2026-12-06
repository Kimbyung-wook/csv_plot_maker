"""Single source of truth for the version/build-date shown in the window title.

Keep __version__ in sync with pyproject.toml's [project].version. BUILD_DATE
is stamped automatically with today's date by "CSV Plot Maker.spec" every
time a standalone executable is built from it (see README.md's build
section) -- no manual edit needed for that part; the value checked in here
is only what a plain `uv run python -m csv_plot_maker.main` (not a built
.exe) shows.
"""

__version__ = "1.13.3"
BUILD_DATE = "2026-12-06"

# (version, date, bullet points) -- newest first, shown verbatim in
# Info > Version History (see ui/version_history_dialog.py). Add a new entry
# here whenever __version__ is bumped; keep each bullet short (개조식) rather
# than a full sentence.
VERSION_HISTORY: list[tuple[str, str, list[str]]] = [
    (
        "1.13.3",
        "2026-12-06",
        [
            "메인 창 정리 3단계: 화면 범위 저장/복원과 드래그 앤 드롭 시리즈 판단을 분리(동작 변화 없음)",
        ],
    ),
    (
        "1.13.2",
        "2026-12-06",
        [
            "메인 창 정리 2단계: 레이아웃·탭 파일 저장/불러오기 코드를 별도 모듈로 분리(동작 변화 없음)",
        ],
    ),
    (
        "1.13.1",
        "2026-12-06",
        [
            "메인 창 정리 1단계: 시리즈 그리기 코드를 별도 모듈로 분리(동작 변화 없음)",
        ],
    ),
    (
        "1.13.0",
        "2026-12-06",
        [
            "큰 CSV 경고 창에 레이아웃 컬럼만 읽기 추가(고른 탭이 쓰는 컬럼만, 행은 전부 읽음)",
            "일부 컬럼만 읽은 파일은 좌측 목록에 (partial) 표시",
        ],
    ),
    (
        "1.12.0",
        "2026-11-24",
        [
            "시리즈 Y data 선택 추가: Value / Difference(직전 값과의 차이) / Speed(차이 ÷ X 간격)",
            "Difference/Speed에서 첫 행·빈 값·X 간격 0은 0으로 표시",
        ],
    ),
    (
        "1.11.0",
        "2026-11-24",
        [
            "레이아웃·탭을 불러올 때 저장된 CSV를 열린 CSV에 짝짓기(열린 순서대로/하나씩 고르기, 부족 경고, 중복 선택 막음)",
            "레이아웃 파일에 CSV 경로를 저장하지 않음(닉네임·색상·탭 이름만)",
            "레이아웃·탭 파일을 불러오는 동안 진행 막대 표시",
            "단축키 추가: Ctrl+O(CSV 열기), Ctrl+W(전체 닫기), Ctrl+L(Load Layout As), Ctrl+T(Load Tab As)",
            "HEX 값 컬럼(0xEF, ef, EF)을 부호 없는 숫자로 자동 변환",
            "변경 기록(CHANGELOG.md)과 문서 검사 테스트 추가",
        ],
    ),
    (
        "1.10.1",
        "2026-11-08",
        [
            "탭이 많아 넘치면 탭 줄 왼쪽에 탭 목록(⋯) 버튼 표시",
            "탭이 넘칠 때 + 버튼을 오른쪽 끝에 고정(탭·스크롤 버튼 가림 수정)",
        ],
    ),
    (
        "1.10.0",
        "2026-11-06",
        [
            "레이아웃 탭 추가(탭별 독립 레이아웃, 이름 변경·복제·순서 변경·닫기)",
            "Save/Load Layout이 모든 탭을 저장·복원(불러올 때 Replace/Append 선택)",
            "탭 단위 저장/불러오기 메뉴 추가(Save Tab As, Load Tab As, Load Tab As New)",
        ],
    ),
    (
        "1.9.5",
        "2026-11-06",
        [
            "CSV를 닫고 다른 CSV를 열 때 간헐적으로 프로그램이 꺼지던 문제 수정",
            "비정상 종료 시 원인 기록(crash.log) 남김",
        ],
    ),
    (
        "1.9.4",
        "2026-11-05",
        [
            "시리즈 선택/해제 시 우측 Configure subplot 창 폭이 바뀌지 않고 유지되도록 수정",
            "X column 콤보박스가 긴 컬럼 이름에 맞춰 넓어지지 않음 -- 전체 이름은 펼친 목록과 툴팁으로 확인",
            "pip용 requirements.txt / requirements-dev.txt(빌드·테스트 포함, Python 3.12.10) 추가",
        ],
    ),
    (
        "1.9.3",
        "2026-10-25",
        [
            "CSV를 열지 않은 상태에서 레이아웃 불러오기 시 \"CSV 파일을 먼저 불러오라\"는 경고 창 표시",
            "실행 파일 빌드 설정(.spec)을 저장소에 포함 -- 기본 onedir, 옵션으로 단일 실행 파일(onefile) 빌드 지원",
        ],
    ),
    (
        "1.9.2",
        "2026-10-05",
        [
            "레이아웃 불러오기 시 저장 당시 파일을 디스크에서 다시 열지 않음 -- 지금 열려 있는 파일에 열린 순서대로 대응 (다른 CSV에도 같은 레이아웃 적용)",
            "대응할 파일이 없어 참조가 끊기는 시리즈는 제거되고 상태표시줄에 개수 안내",
        ],
    ),
    (
        "1.9.1",
        "2026-10-04",
        [
            "좌측 Data 패널에서 이미 다른 subplot에 있는 컬럼을 또 다른 subplot으로 드래그하면 원본이 사라지던 문제 수정 (이제는 그대로 두고 복사 추가됨)",
            "우측 시리즈 목록에서 드래그로 다른 subplot에 옮길 때, 실제 마우스 드래그에서는 간혹 이동이 아니라 복사로 처리되던 문제 수정",
            "실행 파일(.exe) 빌드 시 빌드일자가 자동으로 기록되도록 변경 (수동 수정 불필요)",
        ],
    ),
    (
        "1.9.0",
        "2026-09-11",
        [
            "여러 CSV 파일을 동시에 열어 비교 (파일별 색상 구분, 닫기/전체 닫기, 우클릭으로 닉네임 설정)",
            "한 subplot에 서로 다른 CSV 파일의 데이터를 섞어서 표시 가능",
            "X축 컬럼/오프셋을 시리즈(데이터)마다 개별 설정 -- Style 패널에서 편집",
            "\"Set All to X column config\" 버튼: 선택한 시리즈의 X축 설정을 같은 파일의 다른 시리즈에 일괄 적용",
            "subplot끼리 원하는 조합만 X축 팬/줌을 동기화하는 \"Link X axis\" 기능 추가",
            "레전드/시리즈 목록에 파일명(닉네임) 표시 (파일이 하나뿐이면 생략)",
            "큰 CSV 로딩 전 메모리 부족 경고",
            "좌측 CSV 경로 표시를 폴더 이름까지만 축약",
            "내부 코드 구조 정리 (동작 변화 없음)",
        ],
    ),
    (
        "1.0.0",
        "2026-09-11",
        [
            "정식 배포 버전 번호 부여",
            "시리즈(데이터)별 Scale/Offset 기능 추가",
            "좌측 CSV 창 폭 축소, 설명 문서(DESIGN.md/HowToUse.md) 정비",
        ],
    ),
    (
        "0.4.0",
        "2026-09-09",
        [
            "Header Trimming 키워드 목록 전체 삭제 버튼 추가",
            "데이터 리스트 다중 선택(Ctrl/Shift), 전체 선택(Ctrl+A)",
            "데이터 리스트를 다른 subplot으로 드래그해서 이동",
            "레이아웃 저장 시 Y축 범위/legend 크기도 함께 저장",
            "legend 크기에 \"Tiny\" 옵션 추가",
            "여러 subplot이 같은 X축 데이터를 쓰면 맨 아래 subplot에만 X축 제목 표시",
        ],
    ),
    (
        "0.3.1",
        "2026-08-28",
        [
            "희소(대부분 비어있는) 데이터 컬럼은 선 대신 점(marker)으로 기본 표시",
            "X축 오프셋 기능 및 \"영점 맞추기(Zero at start)\" 자동 계산 추가",
            "X축 설정을 모든 subplot에 한 번에 적용하는 버튼 추가",
            "값이 없는 열도 안전하게 처리 (콤마 누락 데이터 대응)",
            "헤더가 긴 컬럼명을 키워드 목록 기준으로 축약 표시 (Header Trimming 추가)",
            "키워드 이름 중복 시 로딩 실패하던 문제 수정",
        ],
    ),
    (
        "0.2.0 이하",
        "2026-08-24 이전, 초기 버전",
        [
            "CSV 로딩 메모리 사용량 대폭 절감",
            "subplot 격자 크기 변경 시 이중 Y축 잔상 버그 수정",
            "라이트/다크 테마 전환 크래시 수정",
            "Legend 크기 옵션(소/중/대) 추가, 2열 이상일 때 이중 Y축 제목 표시 문제 해결",
            "Y축 라벨 겹침/미표시 문제 수정, 레이아웃 로딩 시 X축 범위 초기화 문제 해결",
            "라이선스 안내 팝업 추가",
            "최초 배포",
        ],
    ),
]
