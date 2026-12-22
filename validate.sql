create temp view expected as
select l.*, b.target_branch as expected_branch, m.target_status as expected_status
from records l
left join branch_map b on b.legacy_branch = l.branch
left join status_map m on m.entity = l.entity and m.legacy_status = l.status
where l.side = 'legacy';

create temp view target as
select entity, id, branch, status, candidate_id, job_order_id
from records where side = 'target';

create temp view comparison as
select e.entity, e.id, e.expected_branch, t.branch as target_branch,
       e.expected_status, t.status as target_status,
       e.candidate_id as expected_candidate, t.candidate_id as target_candidate,
       e.job_order_id as expected_job_order, t.job_order_id as target_job_order
from expected e join target t using (entity, id);

create temp view exceptions as
select entity, id, 'unmapped_source_branch' as code,
       null as expected_branch, null as target_branch,
       'Mapped branch required' as expected_value, branch as observed_value
from expected where expected_branch is null
union
select entity, id, 'unmapped_source_status', expected_branch, null,
       'Mapped status required', status from expected where expected_status is null
union
select entity, id, 'missing_target_record', expected_branch, null,
       'Record present', 'Record absent'
from expected e
where not exists (select 1 from target t where t.entity=e.entity and t.id=e.id)
union
select entity, id, 'unexpected_target_record', null, branch, 'Record absent', 'Record present'
from target t
where not exists (select 1 from expected e where e.entity=t.entity and e.id=t.id)
union
select entity, id, 'invalid_target_branch', null, branch, 'Mapped branch required', branch
from target where branch not in (select target_branch from branch_map)
union
select entity, id, 'invalid_target_status', null, branch, 'Mapped status required', status
from target t where not exists (
    select 1 from status_map m where m.entity=t.entity and m.target_status=t.status
)
union
select entity, id, 'branch_mismatch', expected_branch, target_branch,
       expected_branch, target_branch
from comparison where expected_branch <> target_branch
union
select entity, id, 'status_mismatch', expected_branch, target_branch,
       expected_status, target_status
from comparison where expected_status <> target_status
union
select entity, id, 'candidate_changed', expected_branch, target_branch,
       expected_candidate, target_candidate
from comparison where expected_candidate <> target_candidate
union
select entity, id, 'job_order_changed', expected_branch, target_branch,
       expected_job_order, target_job_order
from comparison where expected_job_order <> target_job_order
union
select entity, id, 'missing_candidate_reference', null, branch, candidate_id, 'Candidate absent'
from target p where entity = 'placements' and not exists (
    select 1 from target c where c.entity = 'candidates' and c.id = p.candidate_id
)
union
select entity, id, 'missing_job_order_reference', null, branch, job_order_id, 'Job order absent'
from target p where entity = 'placements' and not exists (
    select 1 from target j where j.entity = 'job_orders' and j.id = p.job_order_id
);
