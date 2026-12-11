#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""CRM module."""
from core.crm.crm_model import (
    CrmAccountProfile,
    CrmActivity,
    CrmLead,
    CrmOpportunity,
    CrmOpportunityStage,
    CrmTicket,
)

__all__ = [
    "CrmAccountProfile",
    "CrmLead",
    "CrmOpportunityStage",
    "CrmOpportunity",
    "CrmActivity",
    "CrmTicket",
]
