package vn.mani.sqltoolkit.run;

import vn.mani.sqltoolkit.manifest.QueryDefinition;

/** Query + database đích (null với query cấp server). */
public record PlannedQuery(QueryDefinition definition, String database) {
}
