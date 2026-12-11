# -*- coding: utf-8 -*-
"""S47：待办趋势快照 —— 回答「积压是在收敛还是扩大」。

为什么不直接查历史业务表：
- 待办是**实时算出来的**（负库存、逾期、ECN 滞留、对账差异），
  昨天的数字今天算不出来——库存被补了、账款被核销了，历史就消失了；
- 所以必须每天留一个点。只存汇总（总数 + 各组 + 各项计数），
  不存明细：明细每天都在变，落库会迅速膨胀。
"""
from django.db import models

from common.fu_model import RootModel


class TodoCenterSnapshot(RootModel):
    """某一天的待办总量留痕（全公司口径，不按用户裁剪）。"""

    snapshot_date = models.DateField(verbose_name='快照日期')
    total_count = models.IntegerField(default=0, verbose_name='待办总数')
    group_totals = models.JSONField(
        default=dict, blank=True, verbose_name='分组计数（库存/财务/PLM/对账）'
    )
    item_counts = models.JSONField(default=dict, blank=True, verbose_name='各待办项计数')
    threshold = models.JSONField(default=dict, blank=True, verbose_name='阈值参数')
    note = models.CharField(max_length=255, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'erp_todo_center_snapshot'
        ordering = ('-snapshot_date',)
        verbose_name = '待办趋势快照'
        verbose_name_plural = verbose_name
        # 一天一个点：重复采集应覆盖而不是追加，否则趋势线会出现同一天的锯齿。
        # unique_together 自带唯一索引，不再额外加 Index（同列三重索引没有收益）。
        unique_together = [('snapshot_date',)]

    def __str__(self):
        return f'{self.snapshot_date}·{self.total_count} 项'
