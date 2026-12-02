package com.math0235.flixora;

import android.app.job.JobInfo;
import android.app.job.JobParameters;
import android.app.job.JobScheduler;
import android.app.job.JobService;
import android.content.ComponentName;
import android.content.Context;

/** toutes les 15 min sur le Wi-Fi : FLIXORA regarde s'il y a des nouveautés sur le PC et les copie */
public class SyncJob extends JobService {

    static void schedule(Context c) {
        try {
            JobScheduler js = (JobScheduler) c.getSystemService(Context.JOB_SCHEDULER_SERVICE);
            if (js == null) return;
            for (JobInfo j : js.getAllPendingJobs()) if (j.getId() == 4242) return;
            js.schedule(new JobInfo.Builder(4242, new ComponentName(c, SyncJob.class))
                    .setRequiredNetworkType(JobInfo.NETWORK_TYPE_UNMETERED)
                    .setPeriodic(15 * 60 * 1000L)
                    .setPersisted(true)
                    .build());
        } catch (Exception ignored) { }
    }

    @Override
    public boolean onStartJob(JobParameters p) {
        if (!Store.host(this).isEmpty() && !SyncService.running) {
            try { SyncService.start(this); } catch (Exception ignored) { }   // Android peut refuser en arrière-plan : on réessaiera
        }
        Updater.prefetch(this);
        Updater.installIfReady(this);
        return false;
    }

    @Override
    public boolean onStopJob(JobParameters p) { return true; }
}
