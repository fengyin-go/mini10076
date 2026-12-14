from pydantic import BaseModel, ConfigDict, Field


class Intake(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)


class NodeInput(Intake):
    '调度员在管网节点中核对节点名称与所属管段，隔离后下游管段进入停气状态。'
    field_1: str = Field(
        alias='节点编号',
        min_length=1,
    )
    field_2: str = Field(
        alias='节点名称',
        min_length=1,
    )
    field_3: str = Field(
        alias='所属管段',
        min_length=1,
    )
    field_4: str | None = Field(
        alias='节点类型',
        default=None,
    )
    field_5: str | None = Field(
        alias='责任人',
        default=None,
    )
    field_6: str | None = Field(
        alias='备注',
        default=None,
    )


class SegmentInput(Intake):
    '调度员在管段台账中核对起止节点与管径，停气隔离后范围内用户临时停气。'
    field_1: str = Field(
        alias='管段编号',
        min_length=1,
    )
    field_2: str = Field(
        alias='起点节点',
        min_length=1,
    )
    field_3: str = Field(
        alias='终点节点',
        min_length=1,
    )
    field_4: str | None = Field(
        alias='管径',
        default=None,
    )
    field_5: str | None = Field(
        alias='管材',
        default=None,
    )
    field_6: str | None = Field(
        alias='备注',
        default=None,
    )


class PressureInput(Intake):
    '值班员在压力监测中核对压力值与采集时间，标记超限后触发泄漏排查。'
    field_1: str = Field(
        alias='读数编号',
        min_length=1,
    )
    field_2: str = Field(
        alias='节点编号',
        min_length=1,
    )
    field_3: str = Field(
        alias='压力值',
        min_length=1,
    )
    field_4: str | None = Field(
        alias='采集时间',
        default=None,
    )
    field_5: str | None = Field(
        alias='采集设备',
        default=None,
    )
    field_6: str | None = Field(
        alias='备注',
        default=None,
    )


class LeakInput(Intake):
    '接警员在泄漏报警中核对报警来源与报警时间，派发抢修后跟踪处置结果。'
    field_1: str = Field(
        alias='报警单号',
        min_length=1,
    )
    field_2: str = Field(
        alias='节点编号',
        min_length=1,
    )
    field_3: str = Field(
        alias='报警来源',
        min_length=1,
    )
    field_4: str | None = Field(
        alias='报警时间',
        default=None,
    )
    field_5: str | None = Field(
        alias='接警人',
        default=None,
    )
    field_6: str | None = Field(
        alias='备注',
        default=None,
    )


class TeamInput(Intake):
    '调度员在抢修队中核对所属单位与值班电话，出动后按归队时间销账。'
    field_1: str = Field(
        alias='队伍编号',
        min_length=1,
    )
    field_2: str = Field(
        alias='队伍名称',
        min_length=1,
    )
    field_3: str = Field(
        alias='所属单位',
        min_length=1,
    )
    field_4: str | None = Field(
        alias='值班电话',
        default=None,
    )
    field_5: str | None = Field(
        alias='负责人',
        default=None,
    )
    field_6: str | None = Field(
        alias='备注',
        default=None,
    )


class DispatchInput(Intake):
    '抢修队在抢修派单中核对报警单号与派单时间，领取后按到场时间推进。'
    field_1: str = Field(
        alias='派单号',
        min_length=1,
    )
    field_2: str = Field(
        alias='报警单号',
        min_length=1,
    )
    field_3: str = Field(
        alias='队伍编号',
        min_length=1,
    )
    field_4: str | None = Field(
        alias='派单时间',
        default=None,
    )
    field_5: str | None = Field(
        alias='派单人',
        default=None,
    )
    field_6: str | None = Field(
        alias='备注',
        default=None,
    )


class HandleInput(Intake):
    '抢修员在处置记录中核对处置措施与处置时间，登记后由调度员复核。'
    field_1: str = Field(
        alias='处置编号',
        min_length=1,
    )
    field_2: str = Field(
        alias='派单号',
        min_length=1,
    )
    field_3: str = Field(
        alias='处置措施',
        min_length=1,
    )
    field_4: str | None = Field(
        alias='处置时间',
        default=None,
    )
    field_5: str | None = Field(
        alias='处置人',
        default=None,
    )
    field_6: str | None = Field(
        alias='备注',
        default=None,
    )


class RetestInput(Intake):
    '检测员在复测记录中核对复测项目与复测结论，不合格后整改再复测。'
    field_1: str = Field(
        alias='复测单号',
        min_length=1,
    )
    field_2: str = Field(
        alias='节点编号',
        min_length=1,
    )
    field_3: str = Field(
        alias='复测项目',
        min_length=1,
    )
    field_4: str | None = Field(
        alias='复测结论',
        default=None,
    )
    field_5: str | None = Field(
        alias='复测人',
        default=None,
    )
    field_6: str | None = Field(
        alias='备注',
        default=None,
    )


class RestoreInput(Intake):
    '值班经理在恢复供气中核对恢复时间与复测结论，批准后管段才重新供气。'
    field_1: str = Field(
        alias='恢复单号',
        min_length=1,
    )
    field_2: str = Field(
        alias='管段编号',
        min_length=1,
    )
    field_3: str = Field(
        alias='恢复时间',
        min_length=1,
    )
    field_4: str | None = Field(
        alias='批准人',
        default=None,
    )
    field_5: str | None = Field(
        alias='备注',
        default=None,
    )


class ValveInput(Intake):
    '巡检员在阀门台账中核对所属管段与开度状态，关闭后影响下游管段供气。'
    field_1: str = Field(
        alias='阀门编号',
        min_length=1,
    )
    field_2: str = Field(
        alias='所属管段',
        min_length=1,
    )
    field_3: str = Field(
        alias='阀门类型',
        min_length=1,
    )
    field_4: str | None = Field(
        alias='开度状态',
        default=None,
    )
    field_5: str | None = Field(
        alias='责任人',
        default=None,
    )
    field_6: str | None = Field(
        alias='备注',
        default=None,
    )


class ConsumerInput(Intake):
    '客服员在燃气用户中核对用气地址与用户类型，临时停气后等待恢复通知。'
    field_1: str = Field(
        alias='用户编号',
        min_length=1,
    )
    field_2: str = Field(
        alias='用户名称',
        min_length=1,
    )
    field_3: str = Field(
        alias='用气地址',
        min_length=1,
    )
    field_4: str | None = Field(
        alias='用户类型',
        default=None,
    )
    field_5: str | None = Field(
        alias='联系人',
        default=None,
    )
    field_6: str | None = Field(
        alias='备注',
        default=None,
    )


class NoticeInput(Intake):
    '客服员在停气通知中核对通知范围与通知内容，确认送达后留存告知凭据。'
    field_1: str = Field(
        alias='通知编号',
        min_length=1,
    )
    field_2: str = Field(
        alias='管段编号',
        min_length=1,
    )
    field_3: str = Field(
        alias='通知范围',
        min_length=1,
    )
    field_4: str | None = Field(
        alias='通知内容',
        default=None,
    )
    field_5: str | None = Field(
        alias='发送人',
        default=None,
    )
    field_6: str | None = Field(
        alias='备注',
        default=None,
    )


class EscalateInput(Intake):
    '值班经理在升级派发中核对升级原因与升级对象，给出结论后关闭升级。'
    field_1: str = Field(
        alias='升级单号',
        min_length=1,
    )
    field_2: str = Field(
        alias='报警单号',
        min_length=1,
    )
    field_3: str = Field(
        alias='升级原因',
        min_length=1,
    )
    field_4: str | None = Field(
        alias='升级对象',
        default=None,
    )
    field_5: str | None = Field(
        alias='发起人',
        default=None,
    )
    field_6: str | None = Field(
        alias='备注',
        default=None,
    )


class ShiftInput(Intake):
    '交班值班员在值班交接中核对遗留事项与接班人，提交后由接班人确认。'
    field_1: str = Field(
        alias='交接单号',
        min_length=1,
    )
    field_2: str = Field(
        alias='班次名称',
        min_length=1,
    )
    field_3: str = Field(
        alias='交班人',
        min_length=1,
    )
    field_4: str | None = Field(
        alias='接班人',
        default=None,
    )
    field_5: str | None = Field(
        alias='遗留事项',
        default=None,
    )
    field_6: str | None = Field(
        alias='备注',
        default=None,
    )


class DeviceInput(Intake):
    '设备员在监测设备中核对设备型号与校准状态，转入校准后读数暂不采信。'
    field_1: str = Field(
        alias='设备编号',
        min_length=1,
    )
    field_2: str = Field(
        alias='设备型号',
        min_length=1,
    )
    field_3: str = Field(
        alias='所属节点',
        min_length=1,
    )
    field_4: str | None = Field(
        alias='校准状态',
        default=None,
    )
    field_5: str | None = Field(
        alias='责任人',
        default=None,
    )
    field_6: str | None = Field(
        alias='备注',
        default=None,
    )


class ReportInput(Intake):
    '编制人在处置报告中核对报警单号与报告类型，提交后由值班经理审核。'
    field_1: str = Field(
        alias='报告编号',
        min_length=1,
    )
    field_2: str = Field(
        alias='报警单号',
        min_length=1,
    )
    field_3: str = Field(
        alias='报告类型',
        min_length=1,
    )
    field_4: str | None = Field(
        alias='编制人',
        default=None,
    )
    field_5: str | None = Field(
        alias='审核人',
        default=None,
    )
    field_6: str | None = Field(
        alias='备注',
        default=None,
    )


class AuditInput(Intake):
    '档案员在审计记录中核对操作对象与操作类型，归档后作为处置依据留存。'
    field_1: str = Field(
        alias='审计编号',
        min_length=1,
    )
    field_2: str = Field(
        alias='操作对象',
        min_length=1,
    )
    field_3: str = Field(
        alias='操作类型',
        min_length=1,
    )
    field_4: str | None = Field(
        alias='操作人',
        default=None,
    )
    field_5: str | None = Field(
        alias='操作时间',
        default=None,
    )
    field_6: str | None = Field(
        alias='备注',
        default=None,
    )


class DutyInput(Intake):
    '值班长在值班安排中核对值班人与值班岗位，确认后如需调整再登记替班。'
    field_1: str = Field(
        alias='值班编号',
        min_length=1,
    )
    field_2: str = Field(
        alias='值班日期',
        min_length=1,
    )
    field_3: str = Field(
        alias='值班人',
        min_length=1,
    )
    field_4: str | None = Field(
        alias='值班岗位',
        default=None,
    )
    field_5: str | None = Field(
        alias='替班人',
        default=None,
    )
    field_6: str | None = Field(
        alias='备注',
        default=None,
    )


class TraceInput(Intake):
    '档案员在处置追溯中核对报警单号与派单号，生成后供事后核对处置全过程。'
    field_1: str = Field(
        alias='追溯编号',
        min_length=1,
    )
    field_2: str = Field(
        alias='报警单号',
        min_length=1,
    )
    field_3: str = Field(
        alias='派单号',
        min_length=1,
    )
    field_4: str | None = Field(
        alias='生成时间',
        default=None,
    )
    field_5: str | None = Field(
        alias='备注',
        default=None,
    )


class QuotaInput(Intake):
    '计划员在用气配额中核对配额气量与生效月份，调整后影响该用户的可用气量。'
    field_1: str = Field(
        alias='配额编号',
        min_length=1,
    )
    field_2: str = Field(
        alias='用户编号',
        min_length=1,
    )
    field_3: str = Field(
        alias='配额气量',
        min_length=1,
    )
    field_4: str | None = Field(
        alias='生效月份',
        default=None,
    )
    field_5: str | None = Field(
        alias='核定人',
        default=None,
    )
    field_6: str | None = Field(
        alias='备注',
        default=None,
    )


PAYLOADS = {
    'node': NodeInput,
    'segment': SegmentInput,
    'pressure': PressureInput,
    'leak': LeakInput,
    'team': TeamInput,
    'dispatch': DispatchInput,
    'handle': HandleInput,
    'retest': RetestInput,
    'restore': RestoreInput,
    'valve': ValveInput,
    'consumer': ConsumerInput,
    'notice': NoticeInput,
    'escalate': EscalateInput,
    'shift': ShiftInput,
    'device': DeviceInput,
    'report': ReportInput,
    'audit': AuditInput,
    'duty': DutyInput,
    'trace': TraceInput,
    'quota': QuotaInput,
}
