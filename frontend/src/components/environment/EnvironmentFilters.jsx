import { RefreshCw, Search } from 'lucide-react';
import { Button } from '../ui/Button';
import { CATEGORY_LABELS } from './categories';
import './EnvironmentFilters.css';

export function EnvironmentFilters({
  search,
  onSearchChange,
  category,
  onCategoryChange,
  health,
  onHealthChange,
  installedFilter,
  onInstalledFilterChange,
  sortBy,
  onSortByChange,
  scanning,
  onScan,
}) {
  return (
    <div className="ds-projects__toolbar">
      <div className="ds-projects__search-wrap">
        <Search size={14} className="ds-projects__search-icon" />
        <input
          type="search"
          className="ds-input ds-projects__search"
          placeholder="Search tools by name, version, or executable path..."
          value={search}
          onChange={(e) => onSearchChange(e.target.value)}
          aria-label="Search environment tools"
        />
      </div>

      <div className="ds-projects__controls">
        <select
          className="ds-input ds-projects__select"
          value={category}
          onChange={(e) => onCategoryChange(e.target.value)}
          aria-label="Filter by category"
        >
          <option value="all">All Categories</option>
          {Object.entries(CATEGORY_LABELS).map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </select>

        <select
          className="ds-input ds-projects__select"
          value={health}
          onChange={(e) => onHealthChange(e.target.value)}
          aria-label="Filter by health"
        >
          <option value="all">All Health States</option>
          <option value="available">Available</option>
          <option value="warning">Warning</option>
          <option value="missing">Missing</option>
          <option value="error">Error</option>
          <option value="unknown">Unknown</option>
        </select>

        <select
          className="ds-input ds-projects__select"
          value={installedFilter}
          onChange={(e) => onInstalledFilterChange(e.target.value)}
          aria-label="Filter by installation status"
        >
          <option value="all">Installed & Missing</option>
          <option value="installed">Installed Only</option>
          <option value="missing">Missing Only</option>
        </select>

        <select
          className="ds-input ds-projects__select"
          value={sortBy}
          onChange={(e) => onSortByChange(e.target.value)}
          aria-label="Sort tools"
        >
          <option value="category">Sort: Category</option>
          <option value="name">Sort: Name</option>
        </select>

        <Button variant="primary" size="md" onClick={onScan} disabled={scanning}>
          <RefreshCw size={14} />
          <span>{scanning ? 'Scanning...' : 'Scan Environment'}</span>
        </Button>
      </div>
    </div>
  );
}
