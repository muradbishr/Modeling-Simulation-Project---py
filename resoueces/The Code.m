% enhanced_simulation_plots
% Produces PNG figures in folder 'simulation_figures' and a summary_stats.txt.

clear; close all; clc;

% -------------------------
% --- Simulation params ---
% -------------------------
NUM_PATIENTS = 100;
APP_VISIT_TIME_RANGE = [5, 10];
NO_APP_VISIT_TIME_RANGE = [10, 20];
APP_ERROR_RATE = 0.05;
NO_APP_ERROR_RATE = 0.2;
APP_EMERGENCY_SUCCESS_RATE = 0.95;
NO_APP_EMERGENCY_SUCCESS_RATE = 0.6;
RANDOM_SEED = 42;
OUT_DIR = 'simulation_figures';
if ~exist(OUT_DIR, 'dir')
    mkdir(OUT_DIR);
end

rng(RANDOM_SEED, 'twister');

% -------------------------
% --- Run simulation ------
% -------------------------
patient_index = (1:NUM_PATIENTS)';
use_app = false(NUM_PATIENTS,1);
visit_time_min = nan(NUM_PATIENTS,1);
had_error = zeros(NUM_PATIENTS,1);
emergency = zeros(NUM_PATIENTS,1);
emergency_success = nan(NUM_PATIENTS,1);
diagnosed_correct = zeros(NUM_PATIENTS,1);

for i = 1:NUM_PATIENTS
    % 50/50 assignment to app or not
    uses_app = rand < 0.5;
    use_app(i) = uses_app;
    % Use a realistic emergency probability (~15%)
    is_emergency = rand < 0.15;
    emergency(i) = double(is_emergency);
    if uses_app
        visit_time_min(i) = APP_VISIT_TIME_RANGE(1) + (APP_VISIT_TIME_RANGE(2)-APP_VISIT_TIME_RANGE(1))*rand;
        had_error(i) = double(rand < APP_ERROR_RATE);
        if is_emergency
            emergency_success(i) = double(rand < APP_EMERGENCY_SUCCESS_RATE);
        end
        diagnosed_correct(i) = double(rand >= 0.05);
    else
        visit_time_min(i) = NO_APP_VISIT_TIME_RANGE(1) + (NO_APP_VISIT_TIME_RANGE(2)-NO_APP_VISIT_TIME_RANGE(1))*rand;
        had_error(i) = double(rand < NO_APP_ERROR_RATE);
        if is_emergency
            emergency_success(i) = double(rand < NO_APP_EMERGENCY_SUCCESS_RATE);
        end
        diagnosed_correct(i) = double(rand >= 0.2);
    end
end

T = table(patient_index, use_app, visit_time_min, had_error, emergency, emergency_success, diagnosed_correct);

% groups
app_idx = T.use_app == 1;
noapp_idx = T.use_app == 0;
app_tbl = T(app_idx, :);
noapp_tbl = T(noapp_idx, :);

% -------------------------
% --- Helper functions (nested) ---
% -------------------------
function [m, ci] = bootstrap_mean_ci_vec(vec, n_boot, ci_pct)
    if nargin < 2, n_boot = 2000; end
    if nargin < 3, ci_pct = 95; end
    vec = vec(~isnan(vec));
    n = numel(vec);
    if n == 0
        m = NaN; ci = [NaN, NaN]; return;
    end
    boots = zeros(n_boot,1);
    for b = 1:n_boot
        idx = randi(n, n, 1);
        sample = vec(idx);
        boots(b) = mean(sample);
    end
    m = mean(vec);
    lower = prctile(boots, (100-ci_pct)/2);
    upper = prctile(boots, 100-(100-ci_pct)/2);
    ci = [lower, upper];
end

function p = permutation_test_mean(a, b, n_perm)
    if nargin < 3, n_perm = 5000; end
    a = a(~isnan(a)); b = b(~isnan(b));
    obs = abs(mean(a) - mean(b));
    combined = [a; b];
    n = numel(a);
    count = 0;
    for k = 1:n_perm
        perm = combined(randperm(numel(combined)));
        pa = perm(1:n);
        pb = perm(n+1:end);
        if abs(mean(pa) - mean(pb)) >= obs
            count = count + 1;
        end
    end
    p = (count + 1) / (n_perm + 1);
end

function [prop, ci] = bootstrap_prop_ci_vec(binary_vec, n_boot, ci_pct)
    if nargin < 2, n_boot = 2000; end
    if nargin < 3, ci_pct = 95; end
    arr = binary_vec(~isnan(binary_vec));
    n = numel(arr);
    boots = zeros(n_boot,1);
    for b=1:n_boot
        idx = randi(n, n, 1);
        sample = arr(idx);
        boots(b) = mean(sample);
    end
    prop = mean(arr);
    lower = prctile(boots, (100-ci_pct)/2);
    upper = prctile(boots, 100-(100-ci_pct)/2);
    ci = [lower, upper];
end

% -------------------------
% --- Compute stats -------
% -------------------------
app_times = app_tbl.visit_time_min;
noapp_times = noapp_tbl.visit_time_min;

app_time_stats.mean = mean(app_times);
app_time_stats.median = median(app_times);
app_time_stats.std = std(app_times, 1);
app_time_stats.min = min(app_times);
app_time_stats.max = max(app_times);

noapp_time_stats.mean = mean(noapp_times);
noapp_time_stats.median = median(noapp_times);
noapp_time_stats.std = std(noapp_times, 1);
noapp_time_stats.min = min(noapp_times);
noapp_time_stats.max = max(noapp_times);

[app_mean, app_ci] = bootstrap_mean_ci_vec(app_times, 2000, 95);
[noapp_mean, noapp_ci] = bootstrap_mean_ci_vec(noapp_times, 2000, 95);

% try ttest if available (Statistics Toolbox), otherwise use permutation
try
    [h,p_val,ci_t,stats] = ttest2(app_times, noapp_times, 'Vartype','unequal');
catch
    p_val = permutation_test_mean(app_times, noapp_times, 5000);
end

% error rates
app_err_mean = mean(app_tbl.had_error);
noapp_err_mean = mean(noapp_tbl.had_error);

[app_err_mean_boot, app_err_ci] = bootstrap_prop_ci_vec(app_tbl.had_error, 2000, 95);
[noapp_err_mean_boot, noapp_err_ci] = bootstrap_prop_ci_vec(noapp_tbl.had_error, 2000, 95);

% emergency success rates (only among emergencies)
app_emergencies = app_tbl(app_tbl.emergency == 1, :);
noapp_emergencies = noapp_tbl(noapp_tbl.emergency == 1, :);

if ~isempty(app_emergencies)
    app_em_success_rate = mean(app_emergencies.emergency_success(~isnan(app_emergencies.emergency_success)));
else
    app_em_success_rate = NaN;
end
if ~isempty(noapp_emergencies)
    noapp_em_success_rate = mean(noapp_emergencies.emergency_success(~isnan(noapp_emergencies.emergency_success)));
else
    noapp_em_success_rate = NaN;
end

% -------------------------
% --- Plot 1: hist & density
% -------------------------
figure('Units','pixels','Position',[100 100 800 500]);
histogram(app_times, 12, 'Normalization','pdf', 'FaceAlpha',0.6); hold on;
histogram(noapp_times, 12, 'Normalization','pdf', 'FaceAlpha',0.5);
xline(app_time_stats.mean,'--','LineWidth',1.5);
xline(noapp_time_stats.mean,'--','LineWidth',1.5);
xlabel('Visit time (minutes)');
ylabel('Density');
title('Visit Time Distribution — App vs Non-App');
legend(sprintf('With App (n=%d)',height(app_tbl)), sprintf('Without App (n=%d)',height(noapp_tbl)), ...
    sprintf('App mean=%.2f min', app_time_stats.mean), sprintf('NoApp mean=%.2f min', noapp_time_stats.mean), 'Location','Best');
grid on;
set(gcf,'Color','w');
saveas(gcf, fullfile(OUT_DIR,'hist_visit_time.png'));

% -------------------------
% --- Plot 2: Boxplots
% -------------------------
figure('Units','pixels','Position',[100 100 600 600]);
boxplot([app_times; noapp_times], [repmat({'With App'},numel(app_times),1); repmat({'Without App'},numel(noapp_times),1)], 'Colors','k','Symbol','r+');
ylabel('Visit time (minutes)');
title('Visit Time: Boxplot (median, IQR, outliers, mean)');
set(gcf,'Color','w');
saveas(gcf, fullfile(OUT_DIR,'boxplot_visit_time.png'));

% -------------------------
% --- Plot 3: Error rate bar with CI (bootstrap)
% -------------------------
figure('Units','pixels','Position',[100 100 600 500]);
vals = [app_err_mean_boot*100, noapp_err_mean_boot*100];
errs = [(app_err_mean_boot - app_err_ci(1))*100, (noapp_err_mean_boot - noapp_err_ci(1))*100]; % lower diff
bar(1:2, vals);
hold on;
errorbar(1:2, vals, errs, 'k', 'LineStyle','none', 'LineWidth',1.2, 'CapSize',8);
set(gca, 'XTick', 1:2, 'XTickLabel', {'With App', 'Without App'});
ylabel('Error rate (%)');
title('Input/Error Rate with 95% bootstrap CI');
for i=1:2
    text(i, vals(i)+1.5, sprintf('%.1f%%', vals(i)), 'HorizontalAlignment','center');
end
grid on;
set(gcf,'Color','w');
saveas(gcf, fullfile(OUT_DIR,'error_rate_bar_ci.png'));

% -------------------------
% --- Plot 4: Emergency outcomes stacked bar
% -------------------------
app_em_total = height(app_emergencies);
noapp_em_total = height(noapp_emergencies);
app_em_success = sum(app_emergencies.emergency_success == 1);
noapp_em_success = sum(noapp_emergencies.emergency_success == 1);
app_em_fail = app_em_total - app_em_success;
noapp_em_fail = noapp_em_total - noapp_em_success;

figure('Units','pixels','Position',[100 100 600 500]);
labels = categorical({'With App','Without App'});
success_counts = [app_em_success, noapp_em_success];
fail_counts = [app_em_fail, noapp_em_fail];
b = bar([success_counts; fail_counts]', 'stacked');
set(gca, 'XTickLabel', {'With App','Without App'});
ylabel('Number of emergencies');
title('Emergency outcomes (success vs failure)');
legend({'Successful','Failed'}, 'Location','Best');
for i = 1:2
    total = success_counts(i) + fail_counts(i);
    text(i, total + 0.2, sprintf('n=%d', total), 'HorizontalAlignment','center');
end
grid on;
set(gcf,'Color','w');
saveas(gcf, fullfile(OUT_DIR,'emergency_outcomes_stacked.png'));

% -------------------------
% --- Plot 5: Scatter - visit time vs had_error
% -------------------------
figure('Units','pixels','Position',[100 100 700 500]);
jitter = (rand(height(T),1)-0.5)*0.1;
scatter(T.visit_time_min, T.had_error + jitter, 40, 'filled');
yticks([0 1]);
xlabel('Visit time (min)');
ylabel('Had input error (0/1)');
title('Visit time vs. input error (each point = patient)');
grid on;
set(gcf,'Color','w');
saveas(gcf, fullfile(OUT_DIR,'scatter_time_vs_error.png'));

% -------------------------
% --- Plot 6: ECDF
% -------------------------
[x_app, y_app] = ecdf(app_times);
[x_no, y_no] = ecdf(noapp_times);
figure('Units','pixels','Position',[100 100 800 500]);
stairs(x_app, y_app, 'LineWidth',1.5); hold on;
stairs(x_no, y_no, 'LineWidth',1.5);
xlabel('Visit time (min)');
ylabel('ECDF');
title('ECDF of visit times (compare percentiles)');
legend(sprintf('With App (n=%d)',numel(app_times)), sprintf('Without App (n=%d)',numel(noapp_times)), 'Location','Best');
grid on;
set(gcf,'Color','w');
saveas(gcf, fullfile(OUT_DIR,'ecdf_visit_time.png'));

% -------------------------
% --- Print summary stats to console / text file
% -------------------------
summary_text = sprintf([ ...
    'SUMMARY (N = %d)\n' ...
    '--------------------------------\n' ...
    'App users (n=%d):\n' ...
    ' - Visit time mean = %.2f min, median = %.2f, std = %.2f\n' ...
    ' - Visit time 95%% bootstrap mean CI = [%.2f, %.2f]\n' ...
    ' - Error rate = %.2f%%\n' ...
    ' - Emergencies (n) = %d, emergency success rate = %s\n\n' ...
    'Non-app users (n=%d):\n' ...
    ' - Visit time mean = %.2f min, median = %.2f, std = %.2f\n' ...
    ' - Visit time 95%% bootstrap mean CI = [%.2f, %.2f]\n' ...
    ' - Error rate = %.2f%%\n' ...
    ' - Emergencies (n) = %d, emergency success rate = %s\n\n' ...
    'Statistical tests:\n' ...
    ' - Difference in mean visit time p-value = %.4f\n' ...
], NUM_PATIENTS, ...
    height(app_tbl), app_time_stats.mean, app_time_stats.median, app_time_stats.std, app_ci(1), app_ci(2), app_err_mean_boot*100, app_em_total, ...
    height(noapp_tbl), noapp_time_stats.mean, noapp_time_stats.median, noapp_time_stats.std, noapp_ci(1), noapp_ci(2), noapp_err_mean_boot*100, noapp_em_total, ...
    num2str(noapp_em_success_rate), p_val);

% Fix emergency success values string
if ~isnan(app_em_success_rate)
    app_em_succ_str = sprintf('%.2f', app_em_success_rate);
else
    app_em_succ_str = 'N/A';
end
if ~isnan(noapp_em_success_rate)
    noapp_em_succ_str = sprintf('%.2f', noapp_em_success_rate);
else
    noapp_em_succ_str = 'N/A';
end

% Regenerate summary_text with correct emergency strings
summary_text = sprintf([ ...
    'SUMMARY (N = %d)\n' ...
    '--------------------------------\n' ...
    'App users (n=%d):\n' ...
    ' - Visit time mean = %.2f min, median = %.2f, std = %.2f\n' ...
    ' - Visit time 95%% bootstrap mean CI = [%.2f, %.2f]\n' ...
    ' - Error rate = %.2f%%\n' ...
    ' - Emergencies (n) = %d, emergency success rate = %s\n\n' ...
    'Non-app users (n=%d):\n' ...
    ' - Visit time mean = %.2f min, median = %.2f, std = %.2f\n' ...
    ' - Visit time 95%% bootstrap mean CI = [%.2f, %.2f]\n' ...
    ' - Error rate = %.2f%%\n' ...
    ' - Emergencies (n) = %d, emergency success rate = %s\n\n' ...
    'Statistical tests:\n' ...
    ' - Difference in mean visit time p-value = %.4f\n' ...
], NUM_PATIENTS, ...
    height(app_tbl), app_time_stats.mean, app_time_stats.median, app_time_stats.std, app_ci(1), app_ci(2), app_err_mean_boot*100, app_em_total, app_em_succ_str, ...
    height(noapp_tbl), noapp_time_stats.mean, noapp_time_stats.median, noapp_time_stats.std, noapp_ci(1), noapp_ci(2), noapp_err_mean_boot*100, noapp_em_total, noapp_em_succ_str, ...
    p_val);

disp(summary_text);
fid = fopen(fullfile(OUT_DIR,'summary_stats.txt'),'w');
fprintf(fid, '%s\n', summary_text);
fclose(fid);

fprintf('Figures saved to: %s\n', fullfile(pwd, OUT_DIR));
fprintf('To run the analysis on the real CSV dataset, replace the simulation block with:\n');
fprintf('T = readtable(''medical_assistant_synthetic_dataset.csv'');\n');
fprintf('Then rename T.visit_duration_min -> T.visit_time_min or adapt variable names as needed.\n');
