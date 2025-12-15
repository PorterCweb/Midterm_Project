WITH A AS (
				SELECT COALESCE(COUNT(*), 0)+1 AS number 
				FROM proposalfiles 
				WHERE id = 1
			)
SELECT number from A