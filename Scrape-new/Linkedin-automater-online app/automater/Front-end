import React, { useState } from 'react';
import { CreditCard, Users, Activity } from 'lucide-react';
import { Alert, AlertDescription } from '@/components/ui/alert';
import { Button } from '@/components/ui/button';
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from '@/components/ui/dialog';
import { Input } from '@/components/ui/input';
import { Textarea } from '@/components/ui/textarea';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';

const Dashboard = () => {
  const [credits, setCredits] = useState(0);
  const [tasks, setTasks] = useState([]);
  const [showNewTask, setShowNewTask] = useState(false);

  const stats = [
    {
      title: 'Available Credits',
      value: credits,
      icon: <CreditCard className="w-8 h-8 text-blue-500" />,
    },
    {
      title: 'Total Connections',
      value: tasks.reduce((acc, task) => acc + (task.status === 'completed' ? task.max_requests : 0), 0),
      icon: <Users className="w-8 h-8 text-green-500" />,
    },
    {
      title: 'Active Tasks',
      value: tasks.filter(task => task.status === 'pending' || task.status === 'running').length,
      icon: <Activity className="w-8 h-8 text-orange-500" />,
    },
  ];

  const TaskTable = () => (
    <div className="w-full overflow-auto">
      <table className="w-full text-sm">
        <thead>
          <tr className="border-b">
            <th className="text-left p-4 font-medium">Keywords</th>
            <th className="text-left p-4 font-medium">Max Requests</th>
            <th className="text-left p-4 font-medium">Status</th>
          </tr>
        </thead>
        <tbody>
          {tasks.map((task, index) => (
            <tr key={index} className="border-b">
              <td className="p-4">{task.keywords}</td>
              <td className="p-4">{task.max_requests}</td>
              <td className="p-4">
                <span className={`px-2 py-1 rounded ${
                  task.status === 'completed' ? 'bg-green-100 text-green-800' :
                  task.status === 'failed' ? 'bg-red-100 text-red-800' :
                  'bg-yellow-100 text-yellow-800'
                }`}>
                  {task.status}
                </span>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );

  const NewTaskDialog = () => (
    <Dialog open={showNewTask} onOpenChange={setShowNewTask}>
      <DialogContent className="sm:max-w-[425px]">
        <DialogHeader>
          <DialogTitle>Create New Automation Task</DialogTitle>
        </DialogHeader>
        <form onSubmit={(e) => {
          e.preventDefault();
          // Handle task creation
          setShowNewTask(false);
        }} className="space-y-4">
          <div className="space-y-2">
            <label className="text-sm font-medium">Search Keywords</label>
            <Input
              placeholder="e.g. Software Engineer, San Francisco"
              required
            />
          </div>

          <div className="space-y-2">
            <label className="text-sm font-medium">Number of Connections</label>
            <Input
              type="number"
              min="1"
              max="100"
              required
            />
          </div>

          <div className="space-y-2">
            <label className="text-sm font-medium">Connection Note</label>
            <Textarea
              placeholder="Hi, I'd like to connect with you on LinkedIn!"
              rows={4}
              required
            />
          </div>

          <div className="flex justify-end space-x-4 mt-4">
            <Button variant="outline" onClick={() => setShowNewTask(false)}>
              Cancel
            </Button>
            <Button type="submit">
              Create Task
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );

  return (
    <div className="min-h-screen bg-gray-50">
      <div className="max-w-7xl mx-auto py-6 px-4">
        {/* Stats Cards */}
        <div className="grid grid-cols-1 md:grid-cols-3 gap-6 mb-6">
          {stats.map((stat, index) => (
            <Card key={index}>
              <CardContent className="p-6">
                <div className="flex items-center justify-between">
                  <div>
                    <p className="text-sm text-gray-600">{stat.title}</p>
                    <p className="text-2xl font-semibold mt-2">{stat.value}</p>
                  </div>
                  {stat.icon}
                </div>
              </CardContent>
            </Card>
          ))}
        </div>

        {/* Actions */}
        <div className="flex justify-between items-center mb-6">
          <h2 className="text-xl font-semibold">Automation Tasks</h2>
          <div className="space-x-4">
            <Button onClick={() => setShowNewTask(true)}>
              New Task
            </Button>
            <Button variant="outline">
              Buy Credits
            </Button>
          </div>
        </div>

        {/* Tasks Table */}
        <Card>
          <CardContent className="p-0">
            <TaskTable />
          </CardContent>
        </Card>

        {/* New Task Dialog */}
        <NewTaskDialog />

        {/* Status Alerts */}
        {tasks.length === 0 && (
          <Alert className="mt-6">
            <AlertDescription>
              No tasks yet. Create a new task to start automating your LinkedIn connections.
            </AlertDescription>
          </Alert>
        )}
      </div>
    </div>
  );
};

export default Dashboard;