import datetime, time
from django.db import models
from common.fu_model import RootModel as BaseModel


class TicketRecord(BaseModel):
    """
    工单记录
    """
    title = models.CharField(u'标题', max_length=500, blank=True, default='', help_text="工单的标题")
    workflow_id = models.CharField('关联的流程id', max_length=36, help_text='与workflow.Workflow流程关联')
    sn = models.CharField(u'流水号', max_length=25, help_text="工单的流水号")
    state_id = models.CharField('当前状态', max_length=36, help_text='与workflow.State关联')
    parent_ticket_id = models.CharField('父工单id', max_length=36, default='', blank=True, help_text='与ticket.TicketRecord关联')
    parent_ticket_state_id = models.CharField('对应父工单状态id', max_length=36, default='', blank=True, help_text='与workflow.State关联,子工单是关联到父工单的某个状态下的')
    participant_type_id = models.IntegerField('当前处理人类型', default=0, help_text='0.无处理人,1.个人,2.多人,3.部门,4.角色')
    participant = models.CharField('当前处理人', max_length=1000, default='', blank=True, help_text='可以为空(无处理人的情况，如结束状态)、username\多个username(以,隔开)\部门id\角色id\脚本文件名等')
    relation = models.CharField('工单关联人', max_length=1000, default='', blank=True, help_text='工单流转过程中将保存所有相关的人(包括创建人、曾经的待处理人)，用于查询')
    in_add_node = models.BooleanField('加签状态中', default=False, help_text='是否处于加签状态下')
    add_node_man = models.CharField('加签人', max_length=50, default='', blank=True, help_text='加签操作的人，工单当前处理人处理完成后会回到该处理人，当处于加签状态下才有效')
    script_run_last_result = models.BooleanField(u'脚本最后一次执行结果', default=True)
    act_state_id = models.IntegerField('进行状态', default=1, help_text='当前工单的进行状态,详见service.constant_service中定义')
    multi_all_person = models.JSONField('全部处理的结果', max_length=1000, default=dict, blank=True, help_text='需要当前状态处理人全部处理时实际的处理结果，json格式')


class TicketFlowLog(BaseModel):
    """
    工单流转日志
    """
    ticket_id = models.CharField('工单id', max_length=36)
    transition_id = models.CharField('流转id', max_length=36, help_text='与worklow.Transition关联， 为0时表示认为干预的操作')
    suggestion = models.CharField('处理意见', max_length=10000, default='', blank=True)

    participant_type_id = models.IntegerField('处理人类型', help_text='见service.constant_service中定义')
    participant = models.CharField('处理人', max_length=50, default='', blank=True)
    state_id = models.CharField('当前状态id', max_length=36, default='', blank=True)
    intervene_type_id = models.IntegerField('干预类型', default=0, help_text='见service.constant_service中定义')
    ticket_data = models.JSONField('工单数据', default=dict, blank=True, help_text='可以用于记录当前表单数据，json格式')


class TicketCustomField(BaseModel):
    """
    工单自定义字段， 工单自定义字段实际的值。
    """
    name = models.CharField(u'字段名', max_length=50)
    field_key = models.CharField(u'字段标识', max_length=50)
    ticket_id = models.CharField(u'工单id', max_length=36)
    field_type_id = models.IntegerField(u'字段类型', help_text='见service.constant_service中定义')
    char_value = models.CharField('字符串值', max_length=1000, default='', blank=True)
    int_value = models.IntegerField('整形值', default=0, blank=True)
    float_value = models.FloatField('浮点值', default=0.0, blank=True)
    bool_value = models.BooleanField('布尔值', default=False, blank=True)
    # date_value = models.DateField('日期值', default='0001-01-01', blank=True)
    date_value = models.DateField('日期值', default=datetime.datetime.strptime('0001-01-01', "%Y-%m-%d"), blank=True)
    # datetime_value = models.DateTimeField('日期时间值', default='0001-01-01 00:00:00', blank=True)
    datetime_value = models.DateTimeField('日期时间值', default=datetime.datetime.strptime('0001-01-01 00:00:00', '%Y-%m-%d %H:%M:%S'), blank=True)
    # time_value = models.TimeField('时间值', default='00:00:01', blank=True)
    time_value = models.TimeField('时间值', default=datetime.datetime.strptime('00:00:01','%H:%M:%S'), blank=True)
    radio_value = models.CharField('radio值', default='', max_length=50, blank=True)
    checkbox_value = models.CharField('checkbox值', default='', max_length=50, blank=True, help_text='逗号隔开多个选项')
    select_value = models.CharField('下拉列表值', default='', max_length=50, blank=True)
    multi_select_value = models.CharField('多选下拉列表值', default='', max_length=50, blank=True, help_text='逗号隔开多个选项')
    text_value = models.TextField('文本值', default='', blank=True)
    username_value = models.CharField('用户名', max_length=50, default='', blank=True)
    multi_username_value = models.CharField('多选用户名', max_length=1000, default='', blank=True)


class TicketUser(BaseModel):
    """
    工单关系人, 用于加速待办工单及关联工单列表查询
    """
    ticket = models.ForeignKey(TicketRecord, to_field='id', db_constraint=False, on_delete=models.DO_NOTHING)
    username = models.CharField('关系人', max_length=100)
    in_process = models.BooleanField('待处理中', default=False)
    worked = models.BooleanField('处理过', default=False)


class TicketApprovalRecord(BaseModel):
    """
    工单审批记录 - 用于记录每个审批节点的审批详情
    """
    # 审批状态选项
    APPROVAL_STATUS_PENDING = 0  # 待审批
    APPROVAL_STATUS_APPROVED = 1  # 已通过
    APPROVAL_STATUS_REJECTED = 2  # 已拒绝
    APPROVAL_STATUS_TRANSFERRED = 3  # 已转交
    APPROVAL_STATUS_SKIPPED = 4  # 已跳过
    
    APPROVAL_STATUS_CHOICES = [
        (APPROVAL_STATUS_PENDING, '待审批'),
        (APPROVAL_STATUS_APPROVED, '已通过'),
        (APPROVAL_STATUS_REJECTED, '已拒绝'),
        (APPROVAL_STATUS_TRANSFERRED, '已转交'),
        (APPROVAL_STATUS_SKIPPED, '已跳过'),
    ]
    
    ticket = models.ForeignKey(TicketRecord, to_field='id', db_constraint=False, on_delete=models.CASCADE, related_name='approval_records')
    workflow_id = models.CharField('工作流ID', max_length=36)
    state_id = models.CharField('状态ID', max_length=36, help_text='当前审批节点状态ID')
    state_name = models.CharField('状态名称', max_length=100, default='')
    
    # 审批人信息
    approver_type_id = models.IntegerField('审批人类型', default=1, help_text='1.个人,2.多人,3.部门,4.角色,5.上级部门经理,6.发起人,7.本级部门负责人')
    approver = models.CharField('审批人', max_length=1000, help_text='username/部门id/角色id等')
    approver_name = models.CharField('审批人姓名', max_length=100, default='')
    
    # 审批状态
    status = models.IntegerField('审批状态', choices=APPROVAL_STATUS_CHOICES, default=APPROVAL_STATUS_PENDING)
    
    # 审批意见
    comment = models.TextField('审批意见', default='', blank=True)
    
    # 审批时间
    approval_time = models.DateTimeField('审批时间', null=True, blank=True)
    
    # 批次号（用于多级审批）
    batch_no = models.IntegerField('审批批次', default=1, help_text='同一批次的审批需要全部通过才能进入下一节点')
    
    # 是否必需审批
    is_required = models.BooleanField('是否必需', default=True)
    
    # 转交信息
    transferred_from = models.CharField('转交来源', max_length=100, default='', blank=True, help_text='从谁转交过来')
    transferred_to = models.CharField('转交给', max_length=100, default='', blank=True, help_text='转交给谁')
    
    class Meta:
        db_table = 'workflow_ticket_approval_record'
        ordering = ['batch_no', 'sys_create_datetime']
        indexes = [
            models.Index(fields=['ticket', 'status']),
            models.Index(fields=['approver', 'status']),
            models.Index(fields=['workflow_id', 'state_id']),
            models.Index(fields=['batch_no']),
        ]
    
    def __str__(self):
        return f"{self.ticket.sn} - {self.state_name} - {self.approver_name}"


class TicketApprovalBatch(BaseModel):
    """
    审批批次配置 - 用于配置多级审批流程
    """
    # 审批方式
    APPROVAL_MODE_SERIAL = 1  # 串行审批
    APPROVAL_MODE_PARALLEL = 2  # 并行审批
    APPROVAL_MODE_CONDITIONAL = 3  # 条件审批
    
    APPROVAL_MODE_CHOICES = [
        (APPROVAL_MODE_SERIAL, '串行审批'),
        (APPROVAL_MODE_PARALLEL, '并行审批'),
        (APPROVAL_MODE_CONDITIONAL, '条件审批'),
    ]
    
    workflow = models.ForeignKey('core.Workflow', to_field='id', db_constraint=False, on_delete=models.CASCADE)
    state = models.ForeignKey('core.State', to_field='id', db_constraint=False, on_delete=models.CASCADE)
    
    batch_no = models.IntegerField('批次号', default=1)
    batch_name = models.CharField('批次名称', max_length=100, default='')
    
    # 审批方式
    approval_mode = models.IntegerField('审批方式', choices=APPROVAL_MODE_CHOICES, default=APPROVAL_MODE_SERIAL)
    
    # 审批人配置
    approver_type_id = models.IntegerField('审批人类型', default=1, help_text='1.个人,2.多人,3.部门,4.角色,5.上级部门经理,6.发起人,7.本级部门负责人')
    approvers = models.CharField('审批人列表', max_length=2000, default='', help_text='逗号分隔的username/部门id/角色id')
    
    # 通过条件
    pass_condition = models.IntegerField('通过条件', default=100, help_text='并行审批时通过百分比，如100表示全部通过，50表示半数通过')
    
    # 是否允许转交
    allow_transfer = models.BooleanField('允许转交', default=True)
    
    # 转交范围
    transfer_scope = models.CharField('转交范围', max_length=500, default='', blank=True, help_text='可转交给哪些人，空表示不限')
    
    # 审批时限（小时）
    time_limit = models.IntegerField('审批时限(小时)', default=0, help_text='0表示不限')
    
    # 超时处理
    timeout_action = models.IntegerField('超时处理', default=0, help_text='0.不处理,1.自动通过,2.自动拒绝,3.提醒上级')
    
    class Meta:
        db_table = 'workflow_approval_batch'
        ordering = ['workflow', 'state', 'batch_no']
        unique_together = ['workflow', 'state', 'batch_no']
        indexes = [
            models.Index(fields=['workflow', 'state']),
            models.Index(fields=['batch_no']),
        ]
    
    def __str__(self):
        return f"{self.workflow.name} - {self.state.name} - 批次{self.batch_no}"


class WorkflowApprovalNotifyLog(BaseModel):
    """审批 IM 卡片推送日志（企微/钉钉工作通知）"""

    STATUS_PENDING = "pending"
    STATUS_SENT = "sent"
    STATUS_FAILED = "failed"
    STATUS_SKIPPED = "skipped"

    TRIGGER_BATCH_CREATED = "batch_created"
    TRIGGER_TRANSFERRED = "transferred"
    TRIGGER_REMIND = "remind"

    ticket_id = models.CharField("工单ID", max_length=36, db_index=True)
    approval_record_id = models.CharField(
        "审批记录ID", max_length=36, blank=True, default="", db_index=True
    )
    business_type = models.CharField("业务类型", max_length=32, blank=True, default="")
    business_id = models.CharField("业务单据ID", max_length=36, blank=True, default="")
    business_number = models.CharField("业务单号", max_length=64, blank=True, default="")
    channel = models.CharField("渠道", max_length=16, db_index=True)
    recipient_user_id = models.CharField("接收人用户ID", max_length=36, blank=True, default="")
    recipient_username = models.CharField("接收人用户名", max_length=64, blank=True, default="")
    ext_userid = models.CharField("外部用户ID", max_length=128, blank=True, default="")
    title = models.CharField("标题", max_length=256, blank=True, default="")
    summary = models.CharField("摘要", max_length=512, blank=True, default="")
    detail_url = models.CharField("详情链接", max_length=512, blank=True, default="")
    status = models.CharField("状态", max_length=16, default=STATUS_PENDING, db_index=True)
    error_message = models.CharField("错误信息", max_length=512, blank=True, default="")
    provider_msg_id = models.CharField("渠道消息ID", max_length=128, blank=True, default="")
    trigger = models.CharField("触发来源", max_length=32, default=TRIGGER_BATCH_CREATED)

    class Meta:
        db_table = "workflow_approval_notify_log"
        ordering = ["-sys_create_datetime"]
        indexes = [
            models.Index(fields=["ticket_id", "channel"]),
            models.Index(fields=["approval_record_id", "channel", "trigger"]),
        ]

    def __str__(self):
        return f"{self.ticket_id} {self.channel} {self.status}"
