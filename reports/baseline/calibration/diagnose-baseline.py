from __future__ import annotations

import hashlib
import json
from collections import defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[3]
BASELINE = ROOT / 'data' / 'baseline' / '\u0053TM32f103c8t6\u6700\u5c0f\u7cfb\u7edf\u677f'
CALIBRATED = ROOT / 'data' / 'baseline' / 'calibrated' / '\u0053TM32f103c8t6\u6700\u5c0f\u7cfb\u7edf\u677f'
REPORTS = ROOT / 'reports' / 'baseline'
OUT = Path(__file__).resolve().parent


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding='utf-8-sig'))


def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def project_manifest(path: Path) -> dict[str, Any]:
    files = []
    for file in sorted((item for item in path.rglob('*') if item.is_file()), key=lambda item: item.relative_to(path).as_posix()):
        rel = str(file.relative_to(path))
        payload = file.read_bytes()
        files.append({'path': rel, 'bytes': len(payload), 'sha256': sha256_bytes(payload)})
    material = ''.join(f"{item['path']}\t{item['bytes']}\t{item['sha256']}\n" for item in files).encode('utf-8')
    return {
        'root': str(path),
        'entry': next((item for item in files if item['path'] == path.name + '.eprj3'), None),
        'fileCount': len(files),
        'treeSha256': sha256_bytes(material),
        'algorithm': 'SHA256(UTF-8 without BOM of ordinal-sorted relativePath<TAB>bytes<TAB>fileSha256 lines, each LF-terminated)',
        'files': files,
    }


def parse_eprj_records(path: Path) -> tuple[list[tuple[int, dict[str, Any], dict[str, Any]]], dict[str, dict[str, Any]]]:
    records = []
    for line_number, line in enumerate(path.read_text(encoding='utf-8-sig').splitlines(), 1):
        try:
            head_text, body_text = line.split('||', 1)
            head = json.loads(head_text)
            body = json.loads(body_text[:-1] if body_text.endswith('|') else body_text)
        except (ValueError, json.JSONDecodeError):
            continue
        records.append((line_number, head, body))
    components = {head['id']: body for _, head, body in records if head.get('type') == 'COMPONENT' and head.get('id')}
    return records, components


def classify_unconnected(topology: dict[str, Any], schematic_source: Path) -> list[dict[str, Any]]:
    records, raw_components = parse_eprj_records(schematic_source)
    raw_attrs: dict[str, dict[str, Any]] = defaultdict(dict)
    for _, head, body in records:
        if head.get('type') == 'ATTR' and body.get('parentId') in raw_components:
            raw_attrs[body['parentId']][body.get('key', '')] = body.get('value')
    raw_by_designator = {attrs.get('Designator'): record_id for record_id, attrs in raw_attrs.items() if attrs.get('Designator')}
    no_connect: dict[tuple[str, str], dict[str, Any]] = {}
    for line_number, head, body in records:
        if head.get('type') != 'ATTR' or str(body.get('key', '')).casefold() != 'no_connect' or str(body.get('value', '')).casefold() != 'yes':
            continue
        parent = str(body.get('parentId', ''))
        if '-' not in parent:
            continue
        component_id, pin_id = parent.split('-', 1)
        component = raw_components.get(component_id)
        designator = raw_attrs.get(component_id, {}).get('Designator')
        if not component or not designator:
            continue
        part_id = component.get('partId')
        pin_attrs = {
            item.get('key'): item.get('value')
            for _, h, item in records
            if h.get('type') == 'ATTR' and item.get('parentId') == pin_id and item.get('partId') == part_id
        }
        number = str(pin_attrs.get('Pin Number', ''))
        if number:
            no_connect[(designator, number)] = {
                'present': True,
                'recordLine': line_number,
                'recordId': head.get('id'),
                'attribute': 'NO_CONNECT=yes',
                'pinNameFromSource': pin_attrs.get('Pin Name', ''),
            }

    special = {
        ('U3', '2'): ('potential_tab_connection_review', 'high', 'Tab output pin is unconnected; verify the selected device and footprint pin map against its manufacturer datasheet.'),
        ('U4', '4'): ('unused_flow_control_candidate', 'low', 'RTS# is explicitly marked no-connect; retain as a candidate until the interface intent is documented.'),
        ('USB1', 'A5'): ('potential_typec_cc_open', 'high', 'CC1 is explicitly marked no-connect; verify required Type-C pull-down or power-role circuitry.'),
        ('USB1', 'B5'): ('potential_typec_cc_open', 'high', 'CC2 is explicitly marked no-connect; verify required Type-C pull-down or power-role circuitry.'),
        ('USB1', 'A8'): ('unused_sbu_candidate', 'low', 'SUB1 is explicitly marked no-connect; confirm the connector pin role and product mode.'),
        ('USB1', 'B8'): ('unused_sbu_candidate', 'low', 'SUB2 is explicitly marked no-connect; confirm the connector pin role and product mode.'),
    }
    result = []
    for component in topology['schematic']['components']:
        designator = component['designator']
        for pin in component['pins']:
            if pin.get('net'):
                continue
            number = str(pin['number'])
            annotation = no_connect.get((designator, number), {'present': False})
            if (designator, number) in special:
                category, risk, reason = special[(designator, number)]
            elif designator.startswith('TP') and component.get('model') == '\u004d3\u87ba\u4e1d':
                category, risk, reason = ('mechanical_mounting_hole_candidate', 'medium', 'Device and footprint are both M3 screw; no PCB instance existed in the original export, and the pin has no explicit no-connect marker.')
            elif designator in ('SW2', 'SW3'):
                category, risk, reason = ('switch_terminal_open', 'medium', 'The source explicitly marks this switch terminal no-connect; confirm the symbol-to-footprint contact map before treating it as electrically harmless.')
            elif designator == 'USB1' and pin.get('name') == 'EP':
                category, risk, reason = ('connector_ep_role_unknown', 'medium', 'Connector EP pin is explicitly marked no-connect; resolve the footprint/library meaning before accepting.' )
            else:
                category, risk, reason = ('unclassified_open_pin', 'high', 'No validated pin-specific rationale is available.')
            result.append({
                'designator': designator,
                'model': component.get('model', ''),
                'footprint': component.get('footprint', ''),
                'pinNumber': number,
                'pinName': pin.get('name', ''),
                'explicitNoConnect': annotation['present'],
                'noConnectEvidence': annotation,
                'classification': category,
                'risk': risk,
                'reviewStatus': 'pending_review',
                'safeWhitelist': False,
                'reason': reason,
            })
    return sorted(result, key=lambda item: (item['designator'], item['pinNumber']))


def main() -> None:
    topology = load_json(REPORTS / 'project_topology.json')
    calibrated = load_json(OUT / 'calibrated-topology-1.json')
    source_components = {item['designator']: item for item in topology['schematic']['components']}
    pcb_components = {item['designator']: item for item in topology['pcb']['components']}

    def signature(component: dict[str, Any]) -> tuple[tuple[str, str], ...]:
        return tuple(sorted((str(pin['number']), str(pin.get('net') or '')) for pin in component['pins']))

    aliases = []
    for sch_ref in topology['comparison']['schematicOnlyDesignators']:
        sch = source_components[sch_ref]
        candidates = [
            (pcb_ref, pcb)
            for pcb_ref, pcb in pcb_components.items()
            if pcb.get('model') == sch.get('model')
            and pcb.get('footprint') == sch.get('footprint')
            and signature(pcb) == signature(sch)
        ]
        if len(candidates) == 1:
            pcb_ref, pcb = candidates[0]
            aliases.append({'schematicDesignator': sch_ref, 'pcbDesignator': pcb_ref, 'match': 'exact model + footprint + pin/net signature'})

    before_pcb = load_json(REPORTS / 'exports' / 'pcb-drc-result.json')
    before_sch = load_json(REPORTS / 'exports' / 'schematic-drc-result.json')
    before_sync = load_json(OUT / 'sync-and-export-attempt-2.log')['value']
    after = load_json(OUT / 'final-validation.log')['value']
    source_manifest = load_json(REPORTS / 'project-manifest.json')
    current_source_manifest = project_manifest(BASELINE)
    calibrated_manifest = project_manifest(CALIBRATED)
    rollback_manifest = load_json(OUT / 'rollback-snapshot.json')
    after_pcb_json = load_json(OUT / 'exports' / 'after' / 'pcb-netlist-jlceda.json')
    after_sch_json = load_json(OUT / 'exports' / 'after' / 'schematic-netlist-jlceda.json')
    bom_rows = lambda p: max(0, len([line for line in p.read_text(encoding='utf-8-sig').splitlines() if line.strip()]) - 1)
    pin_findings = classify_unconnected(topology, BASELINE / 'sch' / 'Schematic1' / 'P1.esch2')

    classification = {
        'source': {
            'topology': 'reports/baseline/project_topology.json',
            'schematicSource': 'data/baseline/STM32f103c8t6最小系统板/sch/Schematic1/P1.esch2',
            'marker': 'ATTR key=NO_CONNECT value=yes',
            'entryTopologySha256': sha256_bytes((REPORTS / 'project_topology.json').read_bytes()),
        },
        'summary': {
            'unconnectedPinCount': len(pin_findings),
            'explicitNoConnectAnnotationCount': sum(x['explicitNoConnect'] for x in pin_findings),
            'unmarkedOpenPinCount': sum(not x['explicitNoConnect'] for x in pin_findings),
            'safeWhitelistCount': sum(x['safeWhitelist'] for x in pin_findings),
            'reviewRequiredCount': sum(x['reviewStatus'] == 'pending_review' for x in pin_findings),
        },
        'pins': pin_findings,
    }
    (OUT / 'unconnected-pin-classification.json').write_text(json.dumps(classification, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (OUT / 'calibrated-project-manifest.json').write_text(json.dumps(calibrated_manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

    diagnosis = {
        'schemaVersion': '1.0.0',
        'originalBaselineCommit': 'de05b1c',
        'originalBaselineTreeSha256': source_manifest['treeSha256'],
        'originalProjectEntrySha256': source_manifest['entry']['sha256'],
        'originalProjectTreeSha256': source_manifest['treeSha256'],
        'currentOriginalProjectTreeSha256': current_source_manifest['treeSha256'],
        'originalProjectUnchangedSinceBaseline': current_source_manifest['treeSha256'] == source_manifest['treeSha256'],
        'schematicOnlyOriginal': topology['comparison']['schematicOnlyDesignators'],
        'pcbOnlyOriginal': topology['comparison']['pcbOnlyDesignators'],
        'pinSignatureAliases': aliases,
        'schematicOnlyUnmatched': [x for x in topology['comparison']['schematicOnlyDesignators'] if x not in {a['schematicDesignator'] for a in aliases}],
        'pcbOnlyUnmatched': [x for x in topology['comparison']['pcbOnlyDesignators'] if x not in {a['pcbDesignator'] for a in aliases}],
        'bomBefore': {'schematicItemCount': topology['schematic']['summary']['bomItemCount'], 'pcbItemCount': topology['pcb']['summary']['bomItemCount'], 'schematicQuantityTotal': topology['schematic']['summary']['bomQuantityTotal'], 'pcbQuantityTotal': topology['pcb']['summary']['bomQuantityTotal'], 'difference': 'Schematic BOM contains one additional M3 screw row TP1-TP4; PCB pre-sync export has no TP1-TP4 components.'},
        'unconnectedPins': classification['summary'],
        'ncClassificationFile': 'unconnected-pin-classification.json',
        'pcbDrcBefore': {'passed': before_pcb.get('passed'), 'violationCount': before_pcb.get('result', {}).get('totalCount'), 'violations': before_pcb.get('result', {}).get('violations', [])},
        'schematicDrcBefore': before_sch,
        'calibration': {
            'method': 'EDA PCB_Document.importChanges(undefined, true) followed by PCB_Document.save()',
            'sourceCopyBeforeSync': 'rollback-snapshot.json; exact 5-file copy from original project',
            'syncReturn': before_sync['sync'].get('returnValue'),
            'saveReturn': before_sync['sync'].get('saveReturn'),
            'originalProjectModified': False,
            'calibratedProjectManifest': 'calibrated-project-manifest.json',
            'calibratedProjectTreeSha256': calibrated_manifest['treeSha256'],
            'pcbDrcAfterPassed': after['pcb']['drcPassed'],
            'pcbDrcAfter': after['pcb']['drcDetailed'],
            'schematicDrcAfterPassed': after['schematic']['drcPassed'],
            'schematicWarningCountAfter': len(after['schematic']['drcVerbose']),
            'calibratedTopologySummary': {'schematic': calibrated['schematic']['summary'], 'pcb': calibrated['pcb']['summary']},
            'calibratedTopologyDesignatorDiff': calibrated['comparison'],
            'calibratedTopologySha256': sha256_bytes((OUT / 'calibrated-topology-1.json').read_bytes()),
            'calibratedTopologySecondRunSha256': sha256_bytes((OUT / 'calibrated-topology-2.json').read_bytes()),
            'calibratedTopologyRunsIdentical': (OUT / 'calibrated-topology-1.json').read_bytes() == (OUT / 'calibrated-topology-2.json').read_bytes(),
            'exportedBomRows': {'schematic': bom_rows(OUT / 'exports' / 'after' / 'schematic-bom.csv'), 'pcb': bom_rows(OUT / 'exports' / 'after' / 'pcb-bom.csv')},
            'exportedNetlistComponentCounts': {'schematic': len(after_sch_json.get('components', {})), 'pcb': len(after_pcb_json.get('components', {}))},
        },
    }
    (OUT / 'baseline-diagnosis.json').write_text(json.dumps(diagnosis, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'aliases': aliases, 'unconnectedPinSummary': classification['summary'], 'calibratedProjectTreeSha256': calibrated_manifest['treeSha256'], 'pcbDrcAfter': diagnosis['calibration']['pcbDrcAfterPassed'], 'schematicDrcAfter': diagnosis['calibration']['schematicDrcAfterPassed']}, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()

