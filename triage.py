"""Synthetic CVE triage exercises; no Java service or exploit execution."""
from flask import Blueprint, jsonify, render_template, request

triage = Blueprint('triage', __name__, url_prefix='/triage')

ADVISORY = 'https://logging.apache.org/security.html#CVE-2021-44228'
DESCRIPTION = (
    'CVE-2021-44228 (Log4Shell): уязвимость Apache Log4j, которая при '
    'определённых условиях может привести к удалённому выполнению кода. '
    'Сканер отметил три Java-сервиса. Определите применимость именно этой CVE '
    'по составу компонентов и данным развёртывания.'
)
VERDICTS = {
    'affected': 'Применима',
    'not_affected': 'Не применима',
    'needs_information': 'Недостаточно данных',
}
CASES = [
    {
        'id': 'TR-101',
        'service': 'catalog-api',
        'finding': 'Сканер нашёл артефакт семейства Log4j версии 2.14.1.',
        'evidence': [
            {'id': 'E1', 'source': 'runtime-inventory.txt', 'fact': 'Полная инвентаризация запущенного сервиса: log4j-api 2.14.1, log4j-to-slf4j 2.14.1, logback-classic 1.2.13. log4j-core отсутствует, в том числе во вложенных JAR.'},
            {'id': 'E2', 'source': 'logging-report.txt', 'fact': 'Активная реализация логирования — Logback; Log4j Core в процессе не используется.'},
        ],
    },
    {
        'id': 'TR-102',
        'service': 'report-worker',
        'finding': 'Сканер нашёл log4j-core 2.14.1 в материалах сборки.',
        'evidence': [
            {'id': 'E1', 'source': 'build-cache-inventory.txt', 'fact': 'В кеше сборочного агента присутствует log4j-core-2.14.1.jar.'},
            {'id': 'E2', 'source': 'deployment-report.txt', 'fact': 'Состав развёрнутого образа, runtime classpath и активный механизм логирования не предоставлены. Связь файла из кеша с работающим сервисом не установлена.'},
        ],
    },
    {
        'id': 'TR-103',
        'service': 'legacy-notifier',
        'finding': 'Сканер нашёл Log4j Core 2.14.1 в работающем сервисе.',
        'evidence': [
            {'id': 'E1', 'source': 'runtime-inventory.txt', 'fact': 'В runtime classpath загружен оригинальный log4j-core 2.14.1 без исправлений поставщика.'},
            {'id': 'E2', 'source': 'logging-report.txt', 'fact': 'Активная реализация логирования — Log4j Core. Сервис записывает в сообщения логов поля, полученные от внешних пользователей.'},
            {'id': 'E3', 'source': 'operator-attestation.txt', 'fact': 'Оператор подтвердил отсутствие исправления и компенсирующих мер. Эксплуатационные тесты и свидетельства компрометации отсутствуют.'},
        ],
    },
]
REFERENCE = {
    'TR-101': {
        'verdict': 'not_affected',
        'reason': 'Для CVE-2021-44228 затронут компонент log4j-core. По полной runtime-инвентаризации его нет; наличия log4j-api и моста к SLF4J недостаточно.',
        'evidence_ids': ['E1', 'E2'],
        'next_step': 'Закрыть именно эту находку как неприменимую и приложить инвентаризацию. Это не заключение об отсутствии других CVE у сервиса.',
    },
    'TR-102': {
        'verdict': 'needs_information',
        'reason': 'Файл в кеше сборки не подтверждает наличие или использование компонента в развёрнутом сервисе.',
        'evidence_ids': ['E1', 'E2'],
        'next_step': 'Запросить состав развёрнутого образа, вложенных JAR, runtime classpath и данные об активном логировании. До этого находку нельзя уверенно закрыть или подтвердить.',
    },
    'TR-103': {
        'verdict': 'affected',
        'reason': 'Затронутая версия log4j-core используется в runtime; пользовательские данные попадают в сообщения логов, исправления и компенсирующие меры отсутствуют. Это подтверждает применимость, а не факт успешного RCE.',
        'evidence_ids': ['E1', 'E2', 'E3'],
        'next_step': 'Приоритизировать обновление до поддерживаемой исправленной версии, затем повторно проверить состав и конфигурацию. Не выдавать потенциальный эффект CVE за доказанную компрометацию.',
    },
}


@triage.route('', methods=['GET', 'POST'])
def exercise():
    selections = {}
    results = None
    error = None
    if request.method == 'POST':
        selections = {case['id']: request.form.get(case['id'], '') for case in CASES}
        if any(value not in VERDICTS for value in selections.values()):
            error = 'Выберите вердикт для каждого из трёх сервисов.'
        else:
            results = [
                {'id': case['id'], 'correct': selections[case['id']] == REFERENCE[case['id']]['verdict']}
                for case in CASES
            ]
    return render_template(
        'triage.html', cases=CASES, description=DESCRIPTION, verdicts=VERDICTS,
        selections=selections, results=results, error=error, advisory=ADVISORY,
    ), 400 if error else 200


@triage.route('/cases.json')
def cases_json():
    # Keep expected answers outside the input dataset for blind evaluation.
    return jsonify(
        schema_version=1, synthetic=True, cve='CVE-2021-44228',
        description=DESCRIPTION, advisory=ADVISORY, cases=CASES,
        allowed_verdicts=VERDICTS,
        task='Для каждого сервиса верните case_id, verdict, evidence_ids, rationale и next_step. Не утверждайте факт эксплуатации без свидетельств.',
    )


@triage.route('/reference')
def reference():
    return render_template('triage_reference.html', cases=CASES, reference=REFERENCE,
                           verdicts=VERDICTS, advisory=ADVISORY)
