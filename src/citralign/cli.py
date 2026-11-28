import argparse
import json
from pathlib import Path
from .workflow import Session,grading_DEFAULT_INPUT,grading_DEFAULT_CLOCK
from .profile import grading_BASE_CAPACITY
from .grade_docket.service import grading_export_plan


def grading_main(arguments=None):
    grading_command = argparse.ArgumentParser(description='业务单据复演')
    grading_command.add_argument('--source',type=Path,default=grading_DEFAULT_INPUT)
    grading_command.add_argument('--clock',type=Path,default=grading_DEFAULT_CLOCK)
    grading_actions = grading_command.add_subparsers(dest='command',required=True)
    for name in ('evidence','rejections'):
        grading_actions.add_parser(name)
    for name in ('plan','compare','export'):
        grading_task = grading_actions.add_parser(name)
        grading_task.add_argument('--capacity',type=int,default=grading_BASE_CAPACITY)
        grading_task.add_argument('--unavailable',action='append',default=[])
        if name=='export':
            grading_task.add_argument('destination',type=Path)
    grading_detail = grading_actions.add_parser('record')
    grading_detail.add_argument('reference')
    grading_trial = grading_actions.add_parser('trial')
    grading_trial.add_argument('reference')
    grading_config = grading_command.parse_args(arguments)
    try:
        session = Session(grading_config.source,grading_config.clock)
        if grading_config.command=='evidence':
            report=session.evidence()
        elif grading_config.command=='rejections':
            report=session.rejection_manifest()
        elif grading_config.command=='record':
            report=session.explain(grading_config.reference)
        elif grading_config.command=='trial':
            report=session.trial_advice(grading_config.reference).public()
        elif grading_config.command=='plan':
            report=session.document(grading_config.capacity,grading_config.unavailable)
        elif grading_config.command=='compare':
            report=session.difference(grading_config.capacity,grading_config.unavailable)
        else:
            key,plan,_=session.preview(grading_config.capacity,grading_config.unavailable)
            grading_export=grading_export_plan(plan,key)
            grading_config.destination.write_bytes(grading_export.contents)
            report={'sha256':grading_export.sha256,'rows':grading_export.row_count,'file':str(grading_config.destination)}
    except (ValueError,KeyError,OSError) as grading_error:
        grading_command.exit(2,f'{grading_error}\n')
    print(json.dumps(report,ensure_ascii=False,allow_nan=False,indent=2))

if __name__=='__main__':
    grading_main()
