# Tag Aggregation Service v2 - Rollout Strategy

**Document Version**: 1.0  
**Last Updated**: December 9, 2025  
**Status**: Ready for Execution  
**Owner**: Architecture & Platform Teams

---

## 1. EXECUTIVE SUMMARY

### 1.1 Rollout Overview

This document outlines the phased migration strategy from Tag Aggregation Service v1 (legacy) to v2 (greenfield replacement). The rollout follows a conservative approach with automated safety mechanisms to ensure zero customer impact.

**Timeline**: 7 weeks total  
**Risk Level**: LOW  
**Rollback Time**: < 1 minute  
**Expected Downtime**: 0 minutes (zero-downtime deployment)

### 1.2 Key Changes in v2

| Feature | v1 (Legacy) | v2 (Replacement) | Impact |
|---------|-------------|------------------|---------|
| **Deterministic Output** | ❌ No | ✅ Yes | High - Fixes main issue |
| **Idempotency** | ❌ No | ✅ Yes | High - Critical for caching |
| **Input Validation** | ⚠️ Basic | ✅ Comprehensive | Medium - Better reliability |
| **Logging** | ❌ None | ✅ Structured JSON | Medium - Better observability |
| **Metrics** | ❌ None | ✅ Prometheus | Medium - Better monitoring |
| **API Version** | `/aggregate-tags` | `/api/v2/tags` | Low - Backward compatible |

### 1.3 Success Criteria

✅ **Technical Success**:
- All idempotency tests pass (100%)
- P95 latency < 50ms under production load
- Error rate < 0.1%
- Zero customer-reported incidents

✅ **Business Success**:
- No service disruptions during migration
- Consumer services report stable outputs
- Improved cache hit rates (if applicable)

---

## 2. PRE-ROLLOUT CHECKLIST

### 2.1 Prerequisites (Before Week 1)

- [ ] **Code Review**: v2 implementation reviewed and approved
- [ ] **Testing**: All test suites pass (unit, integration, performance)
- [ ] **Security**: Security audit completed, no critical findings
- [ ] **Documentation**: README, API docs, runbooks updated
- [ ] **Monitoring**: Grafana dashboards created and validated
- [ ] **Alerts**: Alert rules configured in Prometheus/Alertmanager
- [ ] **Runbooks**: On-call runbooks updated with v2 troubleshooting
- [ ] **Training**: Team trained on v2 architecture and operations

### 2.2 Infrastructure Setup

- [ ] **Kubernetes**: v2 deployment manifests created
- [ ] **Load Balancer**: Traffic splitting configured
- [ ] **Observability**: Logging pipeline configured for JSON logs
- [ ] **Metrics**: Prometheus scraping v2 `/metrics` endpoint
- [ ] **Dashboards**: Grafana dashboards deployed
- [ ] **Alerts**: Alert rules deployed and tested

### 2.3 Testing Validation

```powershell
# Run full test suite
cd C:\c\workspace\Claude-haiku-4.5
.\scripts\run_tests.ps1

# Expected output:
# ✅ ALL TESTS PASSED
# - Unit Tests: PASS
# - Integration Tests: PASS
# - Performance Tests: PASS
```

- [ ] All tests pass (100% success rate)
- [ ] Performance meets SLOs (P95 < 50ms)
- [ ] Cross-process idempotency validated

### 2.4 Rollback Preparation

- [ ] **Rollback Scripts**: Automated rollback scripts tested
- [ ] **Manual Rollback**: Manual rollback procedure documented
- [ ] **Communication**: Stakeholder communication plan ready
- [ ] **On-Call**: Eng team on-call for rollout window

---

## 3. PHASED ROLLOUT PLAN

### Phase 0: Preparation (Week 0)

**Objective**: Complete pre-rollout checklist

**Activities**:
1. Deploy v2 to staging environment
2. Run smoke tests in staging
3. Load test with production-like traffic
4. Validate monitoring and alerts
5. Conduct team readiness review

**Success Criteria**:
- ✅ All pre-rollout checklist items completed
- ✅ Staging environment validated
- ✅ Team signed off for production rollout

---

### Phase 1: Shadow Traffic (Weeks 1-2)

**Objective**: Validate v2 behavior without impacting production traffic

**Architecture**:
```
┌─────────────┐
│  All Traffic│
└──────┬──────┘
       │
       ▼
┌─────────────────────┐
│   Load Balancer     │
└──────┬──────────────┘
       │
       ├─────────► v1 (100% traffic) ───► Respond to client
       │
       └─────────► v2 (shadow, 0%)  ───► Log only, no response
```

**Activities**:

**Week 1 - Day 1-3**:
1. Deploy v2 to production (shadow mode)
2. Configure traffic mirroring to v2
3. v2 processes requests but doesn't respond
4. Compare v1 vs v2 outputs in logs

```powershell
# Deploy v2 in shadow mode
kubectl apply -f k8s/deployment-shadow.yaml

# Verify deployment
kubectl get pods -l app=tag-service,version=v2
kubectl logs -f deployment/tag-service-v2
```

**Week 1 - Day 4-7**:
1. Analyze v1 vs v2 output comparisons
2. Investigate any discrepancies
3. Measure v2 performance vs v1
4. Validate zero impact on v1

**Week 2 - Validation**:
1. Generate comparison report
2. Review metrics (latency, error rates)
3. Team review meeting: Go/No-Go for Canary

**Monitoring**:
- v2 error rate (should be ~0%)
- v2 latency (P95 < 50ms target)
- Output match rate (v1 == v2 should be 100%)
- Resource utilization (CPU, memory)

**Success Criteria**:
- ✅ v2 error rate < 0.1%
- ✅ v2 P95 latency < 50ms
- ✅ 100% output match between v1 and v2
- ✅ No impact on v1 performance

**Rollback**: If output mismatch > 1%, disable shadow traffic and investigate

---

### Phase 2: Canary Deployment (Week 3)

**Objective**: Route small percentage of traffic to v2 and validate

**Architecture**:
```
┌─────────────┐
│  All Traffic│
└──────┬──────┘
       │
       ▼
┌─────────────────────┐
│   Load Balancer     │
│   (Traffic Split)   │
└──────┬──────────────┘
       │
       ├─────────► v1 (95%)  ───► Respond
       │
       └─────────► v2 (5%)   ───► Respond
```

**Activities**:

**Day 1 (Monday) - Morning**:
```powershell
# Enable 5% traffic to v2
kubectl patch service tag-service -p '{"spec":{"sessionAffinity":"None"}}'
kubectl set image deployment/tag-service-v1 app=tag-service:v1 --selector=version=v1
kubectl set image deployment/tag-service-v2 app=tag-service:v2 --selector=version=v2
kubectl scale deployment tag-service-v1 --replicas=19
kubectl scale deployment tag-service-v2 --replicas=1  # 1 out of 20 = 5%
```

1. Route 5% traffic to v2
2. Monitor dashboards intensively (1-hour war room)
3. Check error rates, latency, logs

**Day 1 - Afternoon**:
1. If metrics look good, continue monitoring
2. If issues detected, immediate rollback

**Day 2-7**:
1. Continue 5% canary
2. Daily metrics review
3. Collect customer feedback (via support)
4. End of week: Go/No-Go decision for gradual rollout

**Monitoring** (Real-time):
```
Metric                     | v1         | v2         | Threshold
---------------------------|------------|------------|------------
Error Rate                 | < 0.1%     | < 0.1%     | ❌ > 1%
P95 Latency               | ~10ms      | < 50ms     | ❌ > 100ms
P99 Latency               | ~20ms      | < 100ms    | ❌ > 200ms
Request Rate              | ~950 RPS   | ~50 RPS    | N/A
Customer Complaints        | 0          | 0          | ❌ > 0
```

**Automated Rollback Triggers**:
- ❌ v2 error rate > 1% for 5 minutes → Auto-rollback
- ❌ v2 P95 latency > 100ms for 10 minutes → Auto-rollback
- ❌ v2 health check failures > 50% → Auto-rollback

**Success Criteria**:
- ✅ v2 error rate ≤ v1 error rate
- ✅ v2 P95 latency < 50ms
- ✅ Zero customer-reported issues
- ✅ No alerts triggered

**Rollback Procedure**:
```powershell
# Immediate rollback (< 1 minute)
kubectl scale deployment tag-service-v2 --replicas=0
kubectl scale deployment tag-service-v1 --replicas=20

# Verify rollback
kubectl get pods -l app=tag-service
# Should show 20 v1 pods, 0 v2 pods
```

---

### Phase 3: Gradual Rollout (Weeks 4-6)

**Objective**: Increase v2 traffic gradually to 100%

**Week 4: 20% → v2**

**Monday Morning**:
```powershell
# Increase v2 to 20%
kubectl scale deployment tag-service-v1 --replicas=16
kubectl scale deployment tag-service-v2 --replicas=4  # 4 out of 20 = 20%
```

**Monitoring**: Same as Phase 2, daily reviews

**Rollback**: If issues, revert to 5% canary

**Week 5: 50% → v2**

**Monday Morning**:
```powershell
# Increase v2 to 50%
kubectl scale deployment tag-service-v1 --replicas=10
kubectl scale deployment tag-service-v2 --replicas=10  # 50/50 split
```

**Monitoring**: Same as Phase 2, daily reviews

**Validation**: This is the critical checkpoint
- Run full comparison tests
- Validate cache behavior (if applicable)
- Check downstream consumer health

**Week 6: 80% → v2**

**Monday Morning**:
```powershell
# Increase v2 to 80%
kubectl scale deployment tag-service-v1 --replicas=4
kubectl scale deployment tag-service-v2 --replicas=16  # 80% v2
```

**Monitoring**: Same as Phase 2, daily reviews

**Success Criteria (Each Week)**:
- ✅ Error rate remains < 0.1%
- ✅ P95 latency remains < 50ms
- ✅ Zero critical incidents
- ✅ Team confidence high

---

### Phase 4: Full Cutover (Week 7)

**Objective**: Route 100% traffic to v2, deprecate v1

**Monday Morning**:
```powershell
# Full cutover to v2
kubectl scale deployment tag-service-v1 --replicas=1  # Keep 1 for emergency
kubectl scale deployment tag-service-v2 --replicas=20  # 100% traffic

# Update service to point to v2
kubectl patch service tag-service -p '{"spec":{"selector":{"version":"v2"}}}'
```

**Activities**:
1. Route 100% traffic to v2
2. Keep 1 v1 pod running (emergency fallback)
3. Intensive monitoring for 48 hours
4. If all stable, announce successful migration

**Week 7 - Day 3+**:
1. Continue monitoring
2. Collect final metrics
3. Generate migration report

**Week 8 - Deprecation**:
```powershell
# After 1 week at 100%, deprecate v1 endpoint
# Update v1 endpoint to return 410 Gone
kubectl delete deployment tag-service-v1

# Update API docs to mark /aggregate-tags as deprecated
```

**Success Criteria**:
- ✅ 100% traffic on v2 for 7 days
- ✅ Error rate < 0.1%
- ✅ P95 latency < 50ms
- ✅ Zero critical incidents
- ✅ Business metrics stable

---

## 4. MONITORING & OBSERVABILITY

### 4.1 Key Metrics to Watch

**Golden Signals**:
1. **Latency**: P50, P95, P99 request duration
2. **Traffic**: Requests per second
3. **Errors**: 4xx/5xx error rates
4. **Saturation**: CPU, memory, pod count

**Business Metrics**:
1. Average tags per request
2. Deduplication ratio
3. Unique tag count distribution

**Dashboard**: http://grafana:3000/d/tag-service-v2

### 4.2 Alerts Configuration

**Critical Alerts** (Page On-Call):
- Error rate > 1% for 5 minutes
- P99 latency > 200ms for 10 minutes
- Service unavailable (all pods down)

**Warning Alerts** (Slack):
- Error rate > 0.5% for 10 minutes
- P95 latency > 75ms for 15 minutes
- Pod restarts > 3 in 10 minutes

### 4.3 Log Analysis

**Search for Errors**:
```bash
# In Kibana/CloudWatch
service:"tag-aggregation-v2" AND level:"ERROR"

# Check for validation errors
service:"tag-aggregation-v2" AND error:"validation_error"
```

**Request Tracing**:
```bash
# Find all logs for a specific request
request_id:"550e8400-e29b-41d4-a716-446655440000"
```

---

## 5. ROLLBACK PROCEDURES

### 5.1 Automated Rollback

**Triggers**:
1. Error rate > 1% for 5 consecutive minutes
2. P99 latency > 200ms for 10 consecutive minutes
3. Health check failures > 50% of pods

**Action** (Automated via Kubernetes HPA):
```yaml
# Auto-scaling rules configured to scale down v2 if unhealthy
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: tag-service-v2
spec:
  scaleTargetRef:
    kind: Deployment
    name: tag-service-v2
  minReplicas: 1
  maxReplicas: 20
  metrics:
  - type: Pods
    pods:
      metric:
        name: error_rate
      target:
        type: AverageValue
        averageValue: "0.01"  # 1% threshold
```

### 5.2 Manual Rollback (Emergency)

**Scenario**: Critical issue detected, immediate rollback needed

**Steps** (< 1 minute execution time):

```powershell
# 1. Immediate traffic shift (< 10 seconds)
kubectl scale deployment tag-service-v2 --replicas=0
kubectl scale deployment tag-service-v1 --replicas=20

# 2. Verify rollback (< 10 seconds)
kubectl get pods -l app=tag-service
# Expected: 20 v1 pods running, 0 v2 pods

# 3. Check error rate (< 10 seconds)
curl http://tag-service/health
# Expected: 200 OK from v1

# 4. Announce rollback (< 30 seconds)
# Post to #incidents Slack channel
# Page on-call team
# Update status page
```

**Communication Template**:
```
🚨 INCIDENT: Tag Service v2 Rollback

Time: [TIMESTAMP]
Action: Rolled back v2 → v1 (100% traffic on v1)
Reason: [ERROR RATE SPIKE / LATENCY ISSUE / OTHER]
Impact: [NONE / MINIMAL / MODERATE]
Status: Investigating

Next Steps:
1. Root cause analysis
2. Fix identified issue
3. Revalidate in staging
4. Retry rollout with fix
```

### 5.3 Partial Rollback

**Scenario**: Issue affects only some traffic patterns

**Steps**:
```powershell
# Roll back to previous percentage (e.g., 50% → 20%)
kubectl scale deployment tag-service-v2 --replicas=4
kubectl scale deployment tag-service-v1 --replicas=16

# Monitor for stabilization
```

---

## 6. POST-ROLLOUT ACTIVITIES

### 6.1 Week 8-9: Stabilization

- [ ] Collect final metrics (7-day average)
- [ ] Generate migration report
- [ ] Post-mortem (if any incidents)
- [ ] Update documentation
- [ ] Team retrospective

### 6.2 Migration Report

**Template**:
```markdown
# Tag Service v2 Migration Report

## Executive Summary
- Migration Start: [DATE]
- Migration Complete: [DATE]
- Total Duration: 7 weeks
- Downtime: 0 minutes
- Incidents: [COUNT]

## Metrics Comparison

| Metric | v1 Baseline | v2 Production | Change |
|--------|-------------|---------------|--------|
| Error Rate | X% | Y% | ±Z% |
| P95 Latency | Xms | Yms | ±Zms |
| Throughput | X RPS | Y RPS | ±Z% |

## Key Achievements
- ✅ Idempotency issues resolved
- ✅ Zero customer incidents
- ✅ Performance targets met

## Lessons Learned
- [LESSON 1]
- [LESSON 2]

## Recommendations
- [REC 1]
- [REC 2]
```

### 6.3 Cleanup

**After 30 days at 100% v2**:

```powershell
# Remove v1 deployment
kubectl delete deployment tag-service-v1
kubectl delete service tag-service-v1

# Remove v1 monitoring dashboards
# Archive v1 code to git tag
git tag v1-deprecated
git push origin v1-deprecated

# Update documentation
# Mark v1 API as 410 Gone
```

---

## 7. CONTINGENCY PLANS

### 7.1 Extended Rollout

**Scenario**: Issues discovered during shadow/canary phase

**Action**:
- Extend Phase 1 (shadow) by 1-2 weeks
- Fix issues in v2
- Revalidate before proceeding

### 7.2 Rollback to v1 Permanently

**Scenario**: Fundamental issue discovered with v2 approach

**Action**:
- Full rollback to v1
- Root cause analysis
- Redesign v2 fix
- Re-plan migration (future)

### 7.3 Parallel Run

**Scenario**: Customer requires additional validation period

**Action**:
- Maintain both v1 and v2 at 50/50 split
- Run for extended period (4-8 weeks)
- Gradual sunset v1 after confidence built

---

## 8. SUCCESS METRICS

### 8.1 Technical Metrics (Continuous)

| Metric | Target | Measurement |
|--------|--------|-------------|
| **Availability** | 99.9% | Uptime monitoring |
| **Error Rate** | < 0.1% | Prometheus metrics |
| **P95 Latency** | < 50ms | Request duration histogram |
| **P99 Latency** | < 100ms | Request duration histogram |
| **Idempotency** | 100% | Integration test results |

### 8.2 Business Metrics (End of Migration)

| Metric | Target | Measurement |
|--------|--------|-------------|
| **Customer Incidents** | 0 | Support tickets |
| **Rollback Events** | 0 | Deployment history |
| **Team Confidence** | High | Survey |
| **Documentation** | Complete | Review checklist |

---

## 9. CONTACT & ESCALATION

### 9.1 Team Contacts

- **Tech Lead**: [NAME] - [EMAIL]
- **Platform Lead**: [NAME] - [EMAIL]
- **On-Call**: PagerDuty rotation
- **Product Owner**: [NAME] - [EMAIL]

### 9.2 Escalation Path

**Level 1**: On-call engineer (immediate response)  
**Level 2**: Tech lead (< 15 minutes)  
**Level 3**: Engineering manager (< 30 minutes)  
**Level 4**: CTO (critical incidents only)

### 9.3 Communication Channels

- **Incidents**: `#incidents` Slack channel
- **Updates**: `#tag-service-migration` Slack channel
- **Status Page**: https://status.company.com

---

## 10. APPENDIX

### 10.1 Quick Reference Commands

```powershell
# Check current traffic split
kubectl get deployment -l app=tag-service -o wide

# View logs
kubectl logs -f deployment/tag-service-v2

# Check metrics
curl http://tag-service-v2:8000/metrics

# Health check
curl http://tag-service-v2:8000/health

# Emergency rollback
kubectl scale deployment tag-service-v2 --replicas=0
kubectl scale deployment tag-service-v1 --replicas=20
```

### 10.2 Testing Commands

```powershell
# Run integration tests
cd C:\c\workspace\Claude-haiku-4.5
pytest tests/test_integration.py -v

# Load test (if locust installed)
locust -f tests/locustfile.py --host=http://tag-service:8000
```

---

**Document Status**: ✅ Ready for Execution  
**Approved By**: Architecture Team  
**Date**: December 9, 2025  
**Next Review**: Post-Migration (Week 9)
